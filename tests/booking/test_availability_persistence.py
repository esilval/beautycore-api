"""
Adaptador de persistencia: ``calculate_available_slots`` con SQLAlchemy.

Hexágono: el dominio ya probado en ``test_booking_logic``; aquí se verifica el puerto de salida (BD).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest
from freezegun import freeze_time

from src.modules.booking.models import Booking, BookingStatus
from src.modules.booking.services import calculate_available_slots
from src.modules.inventory.models import Branch
from src.shared.database import db

UTC = timezone.utc


def test_calculate_respects_buffer_de_cita_en_bd(flask_app, tenant_session_factory):
    tenant_id, user_id, token, _ = tenant_session_factory()
    client = flask_app.test_client()
    br = client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
        data='{"name": "Centro"}',
        content_type="application/json",
    )
    branch_id = uuid.UUID(br.get_json()["id"])
    sv = client.post(
        "/api/v1/inventory/services",
        headers={"Authorization": f"Bearer {token}"},
        data=(
            '{"branch_id": "%s", "name": "Corte", "price": 20000, '
            '"duration_minutes": 60, "buffer_minutes": 15}' % branch_id
        ),
        content_type="application/json",
    )
    service_id = uuid.UUID(sv.get_json()["id"])
    d = date(2025, 7, 10)
    with flask_app.app_context():
        branch = db.session.get(Branch, branch_id)
        branch.opens_at = datetime(2000, 1, 1, 9, 0).time()
        branch.closes_at = datetime(2000, 1, 1, 13, 0).time()
        db.session.commit()
        db.session.add(
            Booking(
                tenant_id=tenant_id,
                service_id=service_id,
                client_id=user_id,
                start_time=datetime(d.year, d.month, d.day, 10, 0, tzinfo=UTC),
                end_time=datetime(d.year, d.month, d.day, 11, 0, tzinfo=UTC),
                status=BookingStatus.CONFIRMED.value,
            )
        )
        db.session.commit()
        slots = calculate_available_slots(
            db.session,
            tenant_id=tenant_id,
            target_date=d,
            branch_id=branch_id,
            service_id=service_id,
            slot_step_minutes=30,
            tz=UTC,
        )
    assert {"start": "09:00", "end": "10:00"} not in slots
    assert any(s["start"] == "11:15" and s["end"] == "12:15" for s in slots)


def test_cancelled_booking_does_not_block(flask_app, tenant_session_factory):
    tenant_id, user_id, token, _ = tenant_session_factory()
    client = flask_app.test_client()
    br = client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
        data='{"name": "Sede"}',
        content_type="application/json",
    )
    branch_id = uuid.UUID(br.get_json()["id"])
    sv = client.post(
        "/api/v1/inventory/services",
        headers={"Authorization": f"Bearer {token}"},
        data=(
            '{"branch_id": "%s", "name": "Barba", "price": 10000, '
            '"duration_minutes": 30, "buffer_minutes": 0}' % branch_id
        ),
        content_type="application/json",
    )
    service_id = uuid.UUID(sv.get_json()["id"])
    d = date(2025, 7, 11)
    with flask_app.app_context():
        branch = db.session.get(Branch, branch_id)
        branch.opens_at = datetime(2000, 1, 1, 8, 0).time()
        branch.closes_at = datetime(2000, 1, 1, 10, 0).time()
        db.session.commit()
        db.session.add(
            Booking(
                tenant_id=tenant_id,
                service_id=service_id,
                client_id=user_id,
                start_time=datetime(d.year, d.month, d.day, 8, 30, tzinfo=UTC),
                end_time=datetime(d.year, d.month, d.day, 9, 0, tzinfo=UTC),
                status=BookingStatus.CANCELLED.value,
            )
        )
        db.session.commit()
        slots = calculate_available_slots(
            db.session,
            tenant_id=tenant_id,
            target_date=d,
            branch_id=branch_id,
            service_id=service_id,
            slot_step_minutes=30,
            tz=UTC,
        )
    assert {"start": "08:00", "end": "08:30"} in slots


def test_wrong_tenant_raises(flask_app, tenant_session_factory):
    tenant_id, user_id, token, _ = tenant_session_factory()
    client = flask_app.test_client()
    br = client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
        data='{"name": "X"}',
        content_type="application/json",
    )
    branch_id = uuid.UUID(br.get_json()["id"])
    sv = client.post(
        "/api/v1/inventory/services",
        headers={"Authorization": f"Bearer {token}"},
        data=(
            '{"branch_id": "%s", "name": "Y", "price": 1, '
            '"duration_minutes": 15, "buffer_minutes": 0}' % branch_id
        ),
        content_type="application/json",
    )
    service_id = uuid.UUID(sv.get_json()["id"])
    with flask_app.app_context():
        with pytest.raises(ValueError, match="Sucursal"):
            calculate_available_slots(
                db.session,
                tenant_id=uuid.uuid4(),
                target_date=date(2025, 7, 12),
                branch_id=branch_id,
                service_id=service_id,
                tz=UTC,
            )


def test_reference_now_fecha_pasada_vacia(flask_app, tenant_session_factory):
    tenant_id, user_id, token, _ = tenant_session_factory()
    client = flask_app.test_client()
    br = client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
        data='{"name": "Z"}',
        content_type="application/json",
    )
    branch_id = uuid.UUID(br.get_json()["id"])
    sv = client.post(
        "/api/v1/inventory/services",
        headers={"Authorization": f"Bearer {token}"},
        data=(
            '{"branch_id": "%s", "name": "Z", "price": 1, '
            '"duration_minutes": 30, "buffer_minutes": 0}' % branch_id
        ),
        content_type="application/json",
    )
    service_id = uuid.UUID(sv.get_json()["id"])
    with flask_app.app_context():
        slots = calculate_available_slots(
            db.session,
            tenant_id=tenant_id,
            target_date=date(2020, 1, 1),
            branch_id=branch_id,
            service_id=service_id,
            tz=UTC,
            reference_now=datetime(2025, 6, 1, 12, 0, tzinfo=UTC),
        )
    assert slots == []


def test_reference_now_mismo_dia_filtra_pasados(flask_app, tenant_session_factory):
    tenant_id, user_id, token, _ = tenant_session_factory()
    client = flask_app.test_client()
    br = client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
        data='{"name": "W"}',
        content_type="application/json",
    )
    branch_id = uuid.UUID(br.get_json()["id"])
    sv = client.post(
        "/api/v1/inventory/services",
        headers={"Authorization": f"Bearer {token}"},
        data=(
            '{"branch_id": "%s", "name": "W", "price": 1, '
            '"duration_minutes": 30, "buffer_minutes": 15}' % branch_id
        ),
        content_type="application/json",
    )
    service_id = uuid.UUID(sv.get_json()["id"])
    target = date(2030, 5, 5)
    with flask_app.app_context(), freeze_time("2030-05-05 11:00:00+00:00"):
        branch = db.session.get(Branch, branch_id)
        branch.opens_at = datetime(2000, 1, 1, 8, 0).time()
        branch.closes_at = datetime(2000, 1, 1, 14, 0).time()
        db.session.commit()
        ref = datetime.now(UTC)
        slots = calculate_available_slots(
            db.session,
            tenant_id=tenant_id,
            target_date=target,
            branch_id=branch_id,
            service_id=service_id,
            slot_step_minutes=30,
            tz=UTC,
            reference_now=ref,
        )
    assert not any(s["start"] == "08:00" for s in slots)
    assert any(s["start"] == "11:00" for s in slots)
