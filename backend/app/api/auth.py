"""Вход, профиль и управление пользователями."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import (ROLE_TITLES, bearer, hash_password, make_token,
                    require_roles, verify_password)
from ..db import get_db
from ..models import User

router = APIRouter(prefix="/api", tags=["auth"])

ROLES = ("admin", "dispatcher", "viewer")


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)


class UserPayload(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    full_name: str = ""
    password: str = Field(min_length=6, max_length=128)
    role: str = "dispatcher"


def _public(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role,
        "role_title": ROLE_TITLES.get(user.role, user.role),
        "active": user.active,
    }


@router.post("/auth/login")
def login(payload: LoginPayload, db: Session = Depends(get_db)) -> dict:
    user = db.scalar(select(User).where(User.username == payload.username.strip().lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="неверный логин или пароль")
    if not user.active:
        raise HTTPException(status_code=403, detail="пользователь заблокирован")

    return {
        "token": make_token(user.id, user.role),
        "user": _public(user),
    }


@router.get("/auth/me")
def me(payload: dict = Depends(bearer), db: Session = Depends(get_db)) -> dict:
    user = db.get(User, payload["uid"])
    if user is None or not user.active:
        raise HTTPException(status_code=401, detail="пользователь не найден")
    return _public(user)


@router.get("/users")
def list_users(_: dict = Depends(require_roles("admin")),
               db: Session = Depends(get_db)) -> list[dict]:
    return [_public(u) for u in db.scalars(select(User).order_by(User.id))]


@router.post("/users")
def create_user(payload: UserPayload,
                _: dict = Depends(require_roles("admin")),
                db: Session = Depends(get_db)) -> dict:
    username = payload.username.strip().lower()
    if payload.role not in ROLES:
        raise HTTPException(status_code=422, detail="неизвестная роль")
    if db.scalar(select(User).where(User.username == username)):
        raise HTTPException(status_code=409, detail="такой логин уже занят")

    user = User(
        username=username,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        active=True,
    )
    db.add(user)
    db.commit()
    return _public(user)


@router.patch("/users/{user_id}")
def update_user(user_id: int, payload: dict = Body(...),
                _: dict = Depends(require_roles("admin")),
                db: Session = Depends(get_db)) -> dict:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="пользователь не найден")

    if "role" in payload:
        if payload["role"] not in ROLES:
            raise HTTPException(status_code=422, detail="неизвестная роль")
        user.role = payload["role"]
    if "active" in payload:
        user.active = bool(payload["active"])
    if payload.get("password"):
        user.password_hash = hash_password(str(payload["password"]))
    if "full_name" in payload:
        user.full_name = str(payload["full_name"]).strip()[:80]

    db.commit()
    return _public(user)
