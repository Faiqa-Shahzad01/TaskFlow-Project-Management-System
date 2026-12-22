"""Registration, login, and current-user endpoints."""
from __future__ import annotations

import random
import re

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth import create_token, hash_password, password_needs_rehash, verify_password
from backend.database import get_db
from backend.models import User
from backend.auth import decode_token

router = APIRouter()
AVATAR_COLORS = ["#4f7cff", "#8b5cf6", "#0ea5a4", "#e879a7", "#d97706", "#0f9d8a", "#6366f1", "#2563eb"]


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Name is required.")
        return value

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


def public_user(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "avatar_color": user.avatar_color}


def get_current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    token = authorization[7:].strip()
    payload = decode_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    user = db.query(User).filter(User.id == int(payload["sub"])).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    email = str(req.email).lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email is already registered.")
    user = User(
        name=req.name,
        email=email,
        password_hash=hash_password(req.password),
        avatar_color=random.choice(AVATAR_COLORS),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered.")
    db.refresh(user)
    return {"token": create_token(user.id, user.email), "user": public_user(user)}


@router.post("/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    email = str(req.email).lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(req.password)
        db.commit()
        db.refresh(user)
    return {"token": create_token(user.id, user.email), "user": public_user(user)}


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return public_user(current_user)
