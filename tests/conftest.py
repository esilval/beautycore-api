"""
Fixtures compartidas (adaptadores de entrada: app Flask, cliente HTTP, BD de prueba).

Los tests de dominio puro del booking no deben depender de estos fixtures.
"""

from __future__ import annotations

import json
import uuid

import pytest

from src.app import create_app
from src.shared.database import db


@pytest.fixture()
def flask_app(tmp_path):
    """App con SQLite en disco (evita límites de :memory: con varias conexiones)."""
    app = create_app()
    db_path = tmp_path / "pytest.db"
    app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_path}",
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-bytes-long",
    )
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture()
def api_client(flask_app):
    return flask_app.test_client()


@pytest.fixture()
def tenant_session_factory(flask_app):
    """
    Crea tenant + admin vía API y devuelve (tenant_id, user_id, token, email).
    """

    def _make(email: str | None = None) -> tuple[uuid.UUID, uuid.UUID, str, str]:
        if email is None:
            email = f"owner-{uuid.uuid4().hex[:8]}@example.com"
        client = flask_app.test_client()
        reg = {
            "tenant_name": f"Tenant {uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "secretpass1",
            "phone": "+573001112233",
            "full_name": "Owner",
        }
        r = client.post(
            "/api/v1/auth/register",
            data=json.dumps(reg),
            content_type="application/json",
        )
        assert r.status_code == 201, r.get_data(as_text=True)
        data = r.get_json()
        tenant_id = uuid.UUID(data["tenant_id"])
        user_id = uuid.UUID(data["user_id"])
        token = client.post(
            "/api/v1/auth/login",
            data=json.dumps({"email": email, "password": "secretpass1"}),
            content_type="application/json",
        ).get_json()["access_token"]
        return tenant_id, user_id, token, email

    return _make
