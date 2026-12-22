"""Authenticated task CRUD, dashboard stats, and CSV export."""
from __future__ import annotations

import csv
import io
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Task, User
from backend.routes.users import get_current_user

router = APIRouter()
Priority = Literal["low", "medium", "high", "urgent"]
TaskStatus = Literal["todo", "in_progress", "completed"]


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    priority: Priority = "medium"
    status: TaskStatus = "todo"
    tag: str = Field(default="General", min_length=1, max_length=50)
    due_date: date | None = None

    @field_validator("title", "tag")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: Priority | None = None
    status: TaskStatus | None = None
    tag: str | None = Field(default=None, min_length=1, max_length=50)
    due_date: date | None = None
    completed: bool | None = None
    position: int | None = Field(default=None, ge=0)

    @field_validator("title", "tag")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value


def task_to_dict(task: Task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description or "",
        "priority": task.priority,
        "status": task.status,
        "tag": task.tag or "General",
        "due_date": task.due_date,
        "completed": bool(task.completed),
        "position": task.position,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


def _csv_safe(value) -> str:
    """Neutralise spreadsheet formula prefixes in user-controlled text."""
    text = "" if value is None else str(value)
    if text[:1] in {"=", "+", "-", "@", "\t", "\r"}:
        return "'" + text
    return text


def _owned_task(task_id: int, user: User, db: Session) -> Task:
    task = db.query(Task).filter(Task.id == task_id, Task.user_id == user.id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


@router.get("/export.csv")
def export_tasks_csv(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tasks = db.query(Task).filter(Task.user_id == current_user.id).order_by(Task.created_at.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Title", "Description", "Status", "Priority", "Tag", "Due Date", "Completed", "Created At"])
    for task in tasks:
        writer.writerow([task.id, _csv_safe(task.title), _csv_safe(task.description), task.status, task.priority, _csv_safe(task.tag),
                         task.due_date or "", bool(task.completed), task.created_at.isoformat() if task.created_at else ""])
    output.seek(0)
    headers = {"Content-Disposition": 'attachment; filename="taskflow-tasks.csv"'}
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv; charset=utf-8", headers=headers)


@router.get("/stats/summary")
def get_stats(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tasks = db.query(Task).filter(Task.user_id == current_user.id).all()
    today = date.today().isoformat()
    total = len(tasks)
    completed = sum(1 for task in tasks if task.status == "completed" or task.completed)
    overdue = sum(1 for task in tasks if task.due_date and task.due_date < today and not task.completed and task.status != "completed")
    due_today = sum(1 for task in tasks if task.due_date == today and not task.completed and task.status != "completed")
    return {
        "total": total,
        "completed": completed,
        "in_progress": sum(1 for task in tasks if task.status == "in_progress" and not task.completed),
        "todo": sum(1 for task in tasks if task.status == "todo" and not task.completed),
        "urgent": sum(1 for task in tasks if task.priority == "urgent" and not task.completed),
        "overdue": overdue,
        "due_today": due_today,
        "completion_rate": round(completed / total * 100, 1) if total else 0.0,
    }


@router.get("/")
def get_tasks(
    status: TaskStatus | None = Query(default=None),
    priority: Priority | None = Query(default=None),
    tag: str | None = Query(default=None, max_length=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Task).filter(Task.user_id == current_user.id)
    if status:
        query = query.filter(Task.status == status)
    if priority:
        query = query.filter(Task.priority == priority)
    if tag:
        query = query.filter(Task.tag == tag)
    tasks = query.order_by(Task.position.asc(), Task.created_at.desc()).all()
    return [task_to_dict(task) for task in tasks]


@router.post("/", status_code=201)
def create_task(req: TaskCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    count = db.query(Task).filter(Task.user_id == current_user.id).count()
    task = Task(
        title=req.title,
        description=req.description,
        priority=req.priority,
        status=req.status,
        tag=req.tag,
        due_date=req.due_date.isoformat() if req.due_date else None,
        completed=req.status == "completed",
        user_id=current_user.id,
        position=count,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task_to_dict(task)


@router.put("/{task_id}")
def update_task(task_id: int, req: TaskUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    task = _owned_task(task_id, current_user, db)
    changes = req.model_dump(exclude_unset=True)
    # `null` is intentionally supported for due_date; ignore nulls on required columns.
    for field, value in list(changes.items()):
        if value is None and field != "due_date":
            changes.pop(field)
    if "status" in changes and changes["status"] is not None:
        task.status = changes["status"]
        task.completed = changes["status"] == "completed"
    elif "completed" in changes:
        task.completed = bool(changes["completed"])
        if task.completed:
            task.status = "completed"
        elif task.status == "completed":
            task.status = "todo"
    for field, value in changes.items():
        if field in {"status", "completed"}:
            continue
        if field == "due_date":
            setattr(task, field, value.isoformat() if value else None)
        else:
            setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task_to_dict(task)


@router.delete("/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    task = _owned_task(task_id, current_user, db)
    db.delete(task)
    db.commit()
    return {"message": "Task deleted successfully."}
