"""TaskFlow FastAPI application."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend.config import CORS_ORIGINS, PROJECT_ROOT
from backend.database import Base, engine
from backend import models  # noqa: F401 - register ORM tables before create_all
from backend.routes import tasks, users

FRONTEND_DIR = PROJECT_ROOT / "frontend"
STATIC_DIR = FRONTEND_DIR / "static"
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="TaskFlow Project Management API",
    version="2.0.0",
    description="A secure, personal task management workspace with Kanban and list views.",
)

if CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

app.include_router(users.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(tasks.router, prefix="/api/tasks", tags=["Tasks"])
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def serve_login():
    return FileResponse(FRONTEND_DIR / "login.html")


@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
def serve_dashboard():
    return FileResponse(FRONTEND_DIR / "dashboard.html")


@app.get("/api/health", tags=["System"])
def health():
    return {"status": "ok", "app": "TaskFlow", "version": app.version}
