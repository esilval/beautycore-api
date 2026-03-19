from __future__ import annotations

import re
import uuid

from flask import jsonify, request
from sqlalchemy import select

from src.modules.identity import identity_bp
from src.modules.identity.models import Tenant, User
from src.modules.identity.schemas import UserLogin, UserRegister
from src.shared.database import db
from src.shared.exceptions import ApiError
from src.shared.security import create_access_token, hash_password, verify_password


def _slugify(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    s = re.sub(r"[-\s]+", "-", s, flags=re.UNICODE).strip("-")
    return (s or "salon")[:100]


def _unique_tenant_slug(base: str) -> str:
    slug = base
    for _ in range(20):
        existing = db.session.scalar(select(Tenant.id).where(Tenant.slug == slug))
        if existing is None:
            return slug
        slug = f"{base[:80]}-{uuid.uuid4().hex[:8]}"
    raise ApiError("No se pudo generar un slug único", status_code=409)


@identity_bp.post("/auth/register")
def auth_register():
    body = UserRegister.model_validate_json(request.get_data() or b"{}")
    email_norm = str(body.email).lower()
    if db.session.scalar(select(User.id).where(User.email == email_norm)):
        raise ApiError("El correo ya está registrado", status_code=409)

    slug_base = _slugify(body.tenant_slug) if body.tenant_slug else _slugify(body.tenant_name)
    slug = _unique_tenant_slug(slug_base)

    tenant = Tenant(name=body.tenant_name.strip(), slug=slug)
    db.session.add(tenant)
    db.session.flush()

    user = User(
        tenant_id=tenant.id,
        email=email_norm,
        password_hash=hash_password(body.password),
        phone=body.phone.strip(),
        full_name=body.full_name.strip(),
        role="ADMIN",
    )
    db.session.add(user)
    db.session.commit()

    return (
        jsonify(
            tenant_id=str(tenant.id),
            user_id=str(user.id),
            slug=tenant.slug,
        ),
        201,
    )


@identity_bp.post("/auth/login")
def auth_login():
    body = UserLogin.model_validate_json(request.get_data() or b"{}")
    email_norm = str(body.email).lower()
    user = db.session.scalar(select(User).where(User.email == email_norm))
    if user is None or not user.password_hash or not verify_password(
        body.password, user.password_hash
    ):
        raise ApiError("Credenciales inválidas", status_code=401)

    token = create_access_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
    )
    return jsonify(access_token=token, token_type="Bearer")
