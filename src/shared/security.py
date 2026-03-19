"""Hashing de contraseñas (bcrypt) y JWT (HS256)."""

from __future__ import annotations

import uuid
import time
from functools import wraps
from typing import Any

import jwt
from flask import current_app, g, request
from passlib.context import CryptContext

from src.shared.exceptions import ApiError

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    return _pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd_context.verify(plain, hashed)


def create_access_token(*, user_id: uuid.UUID, tenant_id: uuid.UUID, role: str) -> str:
    now = int(time.time())
    exp_seconds = current_app.config["JWT_EXPIRATION_SECONDS"]
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "role": role,
        "iat": now,
        "exp": now + exp_seconds,
    }
    return jwt.encode(
        payload,
        current_app.config["JWT_SECRET_KEY"],
        algorithm=current_app.config["JWT_ALGORITHM"],
    )


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token,
        current_app.config["JWT_SECRET_KEY"],
        algorithms=[current_app.config["JWT_ALGORITHM"]],
    )


def require_auth(f):
    """Valida Bearer JWT y rellena ``g.user_id``, ``g.tenant_id`` y ``g.role``."""

    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            raise ApiError("Se requiere token Bearer", status_code=401)
        raw = auth.removeprefix("Bearer ").strip()
        if not raw:
            raise ApiError("Token vacío", status_code=401)
        try:
            claims = decode_token(raw)
        except jwt.ExpiredSignatureError:
            raise ApiError("Token expirado", status_code=401) from None
        except jwt.InvalidTokenError:
            raise ApiError("Token inválido", status_code=401) from None
        try:
            g.user_id = uuid.UUID(claims["sub"])
            g.tenant_id = uuid.UUID(claims["tenant_id"])
            g.role = str(claims["role"])
        except (KeyError, ValueError, TypeError) as e:
            raise ApiError("Token mal formado", status_code=401) from e
        return f(*args, **kwargs)

    return decorated
