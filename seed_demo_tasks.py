"""Seed a realistic, idempotent TaskFlow demo task set for an existing user.

Run from the TaskFlow project root:
    python seed_demo_tasks.py

The script only inserts demo tasks for the selected account. It never deletes
or modifies existing tasks. Re-running it skips matching demo records.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func

from backend.database import Base, SessionLocal, engine
from backend.models import Task, User


DEMO_MARKER = "[TaskFlow demo dataset v1]"


def build_demo_tasks(today: date) -> list[dict]:
    def due(days_from_today: int) -> str:
        return (today + timedelta(days=days_from_today)).isoformat()

    return [
        {
            "title": "Finalize product scope and acceptance criteria",
            "description": "Confirm the first release goals, define what is in scope, and document clear acceptance criteria for the TaskFlow workspace.",
            "priority": "high", "status": "completed", "tag": "Planning", "due_date": due(-5),
        },
        {
            "title": "Create and review the database models",
            "description": "Review the User and Task entities, required fields, ownership relationship, and indexes. Confirm the local SQLite schema is created correctly.",
            "priority": "high", "status": "completed", "tag": "Development", "due_date": due(-4),
        },
        {
            "title": "Implement account registration and sign-in",
            "description": "Build a clear registration and login flow with input validation, helpful error messages, and secure password handling.",
            "priority": "urgent", "status": "in_progress", "tag": "Authentication", "due_date": due(1),
        },
        {
            "title": "Verify signed token authentication",
            "description": "Test token signature verification, expiry handling, invalid tokens, and user-specific access to protected API endpoints.",
            "priority": "high", "status": "in_progress", "tag": "Security", "due_date": due(2),
        },
        {
            "title": "Fix task validation and API error messages",
            "description": "Check empty titles, long descriptions, unsupported priorities, invalid statuses, and malformed due dates. Return clear validation feedback.",
            "priority": "high", "status": "todo", "tag": "Development", "due_date": due(0),
        },
        {
            "title": "Test overdue task and due-date handling",
            "description": "Verify overdue calculations, due-today counts, timezone-safe date comparisons, and the ability to clear a task due date.",
            "priority": "urgent", "status": "todo", "tag": "Testing", "due_date": due(-1),
        },
        {
            "title": "Polish dashboard overview cards",
            "description": "Review total tasks, completed tasks, in-progress tasks, overdue items, and completion-rate presentation for consistency.",
            "priority": "medium", "status": "in_progress", "tag": "Design", "due_date": due(3),
        },
        {
            "title": "Complete Kanban drag-and-drop interactions",
            "description": "Check moving cards between To do, In progress, and Completed columns. Confirm that status and completion values stay synchronised.",
            "priority": "high", "status": "todo", "tag": "Frontend", "due_date": due(5),
        },
        {
            "title": "Add task search and filter coverage",
            "description": "Verify search across task titles, descriptions, and tags, plus status, priority, due-today, and overdue filters.",
            "priority": "medium", "status": "todo", "tag": "Frontend", "due_date": due(7),
        },
        {
            "title": "Validate CSV export with sample tasks",
            "description": "Export the signed-in user's tasks and inspect columns, dates, special characters, and spreadsheet formula-injection protection.",
            "priority": "medium", "status": "completed", "tag": "Reporting", "due_date": due(-2),
        },
        {
            "title": "Write the developer setup and usage guide",
            "description": "Document Python setup, environment variables, database configuration, application startup, API documentation, and test commands.",
            "priority": "medium", "status": "todo", "tag": "Documentation", "due_date": due(4),
        },
        {
            "title": "Capture polished portfolio screenshots",
            "description": "Prepare clear screenshots of the login page, dashboard, Kanban board, task list, filters, and task editor using fictional demo content.",
            "priority": "low", "status": "todo", "tag": "Portfolio", "due_date": due(9),
        },
        {
            "title": "Test responsive layout on mobile screens",
            "description": "Check sidebar navigation, dashboard cards, Kanban usability, dialogs, and form controls at phone and tablet widths.",
            "priority": "high", "status": "todo", "tag": "Testing", "due_date": due(6),
        },
        {
            "title": "Review keyboard navigation and accessibility",
            "description": "Check visible focus states, labels, button names, dialog focus behaviour, contrast, and keyboard shortcuts without a mouse.",
            "priority": "medium", "status": "in_progress", "tag": "Quality", "due_date": due(8),
        },
        {
            "title": "Prepare a repeatable release checklist",
            "description": "List pre-release checks for tests, dependency installation, environment configuration, database backup, README accuracy, and Git status.",
            "priority": "low", "status": "todo", "tag": "Planning", "due_date": due(12),
        },
        {
            "title": "Organize a safe local database backup",
            "description": "Confirm the local database and generated secret key remain outside source control, and document a safe backup and restore procedure.",
            "priority": "medium", "status": "completed", "tag": "Operations", "due_date": due(-3),
        },
        {
            "title": "Record a short TaskFlow product walkthrough",
            "description": "Plan a concise demo showing sign-in, adding a task, changing status, filtering the board, and reviewing dashboard statistics.",
            "priority": "low", "status": "todo", "tag": "Portfolio", "due_date": due(16),
        },
        {
            "title": "Plan improvements for the next development sprint",
            "description": "Review feedback and prioritise future enhancements such as subtasks, recurring tasks, labels, reminders, and optional team collaboration.",
            "priority": "medium", "status": "todo", "tag": "Planning", "due_date": due(20),
        },
    ]


def main() -> int:
    print("TaskFlow — Demo Task Import")
    print("---------------------------")
    email = input("Enter the email address of your TaskFlow account: ").strip().lower()
    if not email:
        print("No email entered. Nothing was changed.")
        return 1

    # The application normally creates tables on startup; this is safe if they exist.
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = db.query(User).filter(func.lower(User.email) == email).first()
        if user is None:
            print("Account not found. Register in TaskFlow first, then run this script again.")
            return 2

        records = build_demo_tasks(date.today())
        existing = {
            (task.title, task.tag)
            for task in db.query(Task).filter(Task.user_id == user.id).all()
        }
        max_position = db.query(func.max(Task.position)).filter(Task.user_id == user.id).scalar()
        next_position = (max_position if max_position is not None else -1) + 1

        added = 0
        skipped = 0
        for record in records:
            key = (record["title"], record["tag"])
            if key in existing:
                skipped += 1
                continue
            status = record["status"]
            task_values = dict(record)
            task_values["description"] = f'{record["description"]}\n\n{DEMO_MARKER}'
            db.add(Task(
                **task_values,
                completed=(status == "completed"),
                position=next_position,
                user_id=user.id,
            ))
            next_position += 1
            added += 1
        db.commit()

        print("\nImport complete")
        print("Account:  ", user.email)
        print("Added:    ", added)
        print("Skipped:  ", skipped)
        print("Total demo tasks available: 18")
        print("\nRefresh http://127.0.0.1:8000/dashboard to see your tasks.")
        print("Demo records are fictional sample tasks. Existing tasks were not deleted or modified.")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
