"""Аутентификация и роли.

Без внешних зависимостей: пароль — PBKDF2-SHA256 со солью, токен —
подписанный HMAC(payload) без хранения сессий. Для учебного проекта этого
достаточно; в проде сюда встаёт полноценный OAuth/JWT с ротацией ключей.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import Depends, Header, HTTPException, status

SECRET = os.getenv("WARETWIN_SECRET", "waretwin-demo-secret-change-me")
TOKEN_TTL = 60 * 60 * 12  # 12 часов

ROLE_TITLES = {
    "admin": "Администратор",
    "dispatcher": "Диспетчер",
    "viewer": "Наблюдатель",
}


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or base64.b16encode(os.urandom(8)).decode()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000)
    return f"pbkdf2${salt}${base64.b64encode(digest).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt, _ = stored.split("$", 2)
    except ValueError:
        return False
    if scheme != "pbkdf2":
        return False
    return hmac.compare_digest(hash_password(password, salt), stored)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def make_token(user_id: int, role: str, ttl: int = TOKEN_TTL) -> str:
    payload = {"uid": user_id, "role": role, "exp": int(time.time()) + ttl}
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    signature = hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest()
    return f"{body}.{_b64(signature)}"


def read_token(token: str) -> dict | None:
    try:
        body, signature = token.split(".", 1)
    except ValueError:
        return None
    expected = hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(_b64(expected), signature):
        return None
    try:
        payload = json.loads(_unb64(body))
    except (ValueError, json.JSONDecodeError):
        return None
    if payload.get("exp", 0) < time.time():
        return None
    return payload


def bearer(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="требуется вход: нет токена")
    payload = read_token(authorization.split(" ", 1)[1].strip())
    if payload is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="сессия истекла — войдите заново")
    return payload


def require_roles(*roles: str):
    """Зависимость FastAPI: пускает только указанные роли."""

    def dependency(payload: dict = Depends(bearer)) -> dict:
        if payload.get("role") not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"роль «{ROLE_TITLES.get(payload.get('role'), payload.get('role'))}» "
                       "не может выполнять это действие",
            )
        return payload

    return dependency
