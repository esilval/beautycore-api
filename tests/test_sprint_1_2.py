import json
import uuid

import pytest

from src.app import create_app
from src.shared.database import db


@pytest.fixture()
def app(tmp_path):
    app = create_app()
    db_path = tmp_path / "test.db"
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
def client(app):
    return app.test_client()


def test_register_login_and_inventory_isolation(client):
    reg = {
        "tenant_name": "Salón Demo",
        "email": "admin@example.com",
        "password": "secretpass1",
        "phone": "+573001234567",
        "full_name": "Admin Demo",
    }
    r1 = client.post(
        "/api/v1/auth/register",
        data=json.dumps(reg),
        content_type="application/json",
    )
    assert r1.status_code == 201
    tenant_id = r1.get_json()["tenant_id"]

    r2 = client.post(
        "/api/v1/auth/login",
        data=json.dumps({"email": "admin@example.com", "password": "secretpass1"}),
        content_type="application/json",
    )
    assert r2.status_code == 200
    token = r2.get_json()["access_token"]

    r3 = client.get("/api/v1/inventory/branches")
    assert r3.status_code == 401

    r4 = client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
        data=json.dumps({"name": "Sede Centro"}),
        content_type="application/json",
    )
    assert r4.status_code == 201
    assert r4.get_json()["tenant_id"] == tenant_id

    r5 = client.get(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r5.status_code == 200
    assert len(r5.get_json()) == 1


def test_branches_list_never_leaks_other_tenant(client):
    """Dos tenants: el token solo ve sus sucursales."""
    def register(email: str, name: str):
        client.post(
            "/api/v1/auth/register",
            data=json.dumps(
                {
                    "tenant_name": name,
                    "email": email,
                    "password": "secretpass1",
                    "phone": "+57300" + str(uuid.uuid4().int % 10_000_000),
                    "full_name": "U",
                }
            ),
            content_type="application/json",
        )

    register("a@x.com", "Tenant A")
    register("b@x.com", "Tenant B")

    ta = client.post(
        "/api/v1/auth/login",
        data=json.dumps({"email": "a@x.com", "password": "secretpass1"}),
        content_type="application/json",
    ).get_json()["access_token"]
    tb = client.post(
        "/api/v1/auth/login",
        data=json.dumps({"email": "b@x.com", "password": "secretpass1"}),
        content_type="application/json",
    ).get_json()["access_token"]

    client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {ta}"},
        data=json.dumps({"name": "Only A"}),
        content_type="application/json",
    )
    client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {tb}"},
        data=json.dumps({"name": "Only B"}),
        content_type="application/json",
    )

    la = client.get(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {ta}"},
    ).get_json()
    lb = client.get(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {tb}"},
    ).get_json()
    assert {x["name"] for x in la} == {"Only A"}
    assert {x["name"] for x in lb} == {"Only B"}


def test_booking_status_route(client):
    r = client.get("/api/v1/booking/status")
    assert r.status_code == 200
    assert r.get_json()["module"] == "booking"
