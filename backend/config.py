"""Application configuration with safe local defaults."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env", override=False)

ENVIRONMENT = os.getenv("APP_ENV", "development").strip().lower()
INSTANCE_DIR = Path(os.getenv("TASKFLOW_INSTANCE_DIR", PROJECT_ROOT / "instance")).resolve()
INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
if not SECRET_KEY:
    if ENVIRONMENT == "production":
        raise RuntimeError("SECRET_KEY must be set when APP_ENV=production.")
    key_file = INSTANCE_DIR / ".secret_key"
    try:
        SECRET_KEY = key_file.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        SECRET_KEY = secrets.token_urlsafe(48)
        key_file.write_text(SECRET_KEY, encoding="utf-8")
        try:
            key_file.chmod(0o600)
        except OSError:
            pass

_default_db_file = INSTANCE_DIR / "taskflow.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{_default_db_file.as_posix()}").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

if ENVIRONMENT == "production" and DATABASE_URL.startswith("sqlite"):
    raise RuntimeError("Production deployments must use a persistent database such as PostgreSQL; SQLite serverless storage is ephemeral.")

TOKEN_TTL_SECONDS = int(os.getenv("TOKEN_TTL_SECONDS", "604800"))
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()]
