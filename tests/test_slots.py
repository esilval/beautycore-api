"""
Escenarios de prueba para el algoritmo de slots (specs/available_slots.md).

Cubre:
- Traslape semiabierto [start, end) y equivalencia con la fórmula del spec.
- Día sin citas vs con citas y buffer de limpieza.
- Límites que no se traslapan (contacto en el fin).
- Salto tras colisión (optimización).
- Cierre de sucursal: servicio debe terminar antes del cierre; T_total no puede pasar el cierre.
- Integración mínima con SQLAlchemy (calculate_available_slots).
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest

from src.app import create_app
from src.modules.booking.models import Booking, BookingStatus
from src.modules.booking.services import (
    calculate_available_slots,
    compute_available_slots,
    intervals_overlap_half_open,
)
from src.modules.identity.models import Tenant, User
from src.modules.inventory.models import Branch, Service
from src.shared.database import db

UTC = timezone.utc


def dt(d: date, h: int, m: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, h, m, tzinfo=UTC)


@pytest.mark.parametrize(
    "a0,a1,b0,b1,expected",
    [
        # Sin traslape separados
        (dt(date(2025, 6, 1), 8), dt(date(2025, 6, 1), 9), dt(date(2025, 6, 1), 10), dt(date(2025, 6, 1), 11), False),
        # Contacto fin/inicio: [8,9) y [9,10)
        (dt(date(2025, 6, 1), 8), dt(date(2025, 6, 1), 9), dt(date(2025, 6, 1), 9), dt(date(2025, 6, 1), 10), False),
        # Traslape parcial
        (dt(date(2025, 6, 1), 8), dt(date(2025, 6, 1), 10), dt(date(2025, 6, 1), 9), dt(date(2025, 6, 1), 11), True),
        # Contención
        (dt(date(2025, 6, 1), 8), dt(date(2025, 6, 1), 12), dt(date(2025, 6, 1), 9), dt(date(2025, 6, 1), 10), True),
    ],
)
def test_intervals_overlap_half_open_scenarios(a0, a1, b0, b1, expected):
    assert intervals_overlap_half_open(a0, a1, b0, b1) is expected
    # Spec: max(s1,s2) < min(e1,e2) con extremos como en intervalos cerrados [s,e)
    assert (max(a0, b0) < min(a1, b1)) is expected


def test_compute_empty_busy_regular_step():
    d = date(2025, 6, 1)
    day_open = dt(d, 8, 0)
    day_close = dt(d, 10, 0)
    duration = timedelta(minutes=30)
    buffer = timedelta(minutes=15)
    step = timedelta(minutes=30)
    slots = compute_available_slots(
        day_open=day_open,
        day_close=day_close,
        service_duration=duration,
        service_buffer=buffer,
        busy_intervals=[],
        slot_step=step,
    )
    # 8:00–8:30; 8:30–9:00; 9:00–9:30. A las 9:30, P termina 10:45 > cierre 10:00 → no hay más slots.
    assert slots == [
        {"start": "08:00", "end": "08:30"},
        {"start": "08:30", "end": "09:00"},
        {"start": "09:00", "end": "09:30"},
    ]


def test_compute_busy_includes_cleaning_buffer_extension():
    """Ocupado = [cita.start, cita.end + buffer_cita)."""
    d = date(2025, 6, 1)
    day_open = dt(d, 8, 0)
    day_close = dt(d, 12, 0)
    # Cita 9:00–10:00 (60 min) + 15 min limpieza => bloquea hasta 10:15
    busy = [(dt(d, 9, 0), dt(d, 10, 15))]
    duration = timedelta(minutes=30)
    buffer = timedelta(minutes=15)
    t_total = duration + buffer  # 45 min
    slots = compute_available_slots(
        day_open=day_open,
        day_close=day_close,
        service_duration=duration,
        service_buffer=buffer,
        busy_intervals=busy,
        slot_step=timedelta(minutes=30),
    )
    # 8:00–8:30 OK. 8:30–9:00: P=[8:30,9:15) traslapa [9:00,10:15)? 8:30<10:15 y 9:00<9:15 -> sí
    assert {"start": "08:00", "end": "08:30"} in slots
    assert {"start": "08:30", "end": "09:00"} not in slots
    # Tras salto a 10:15, primer hueco 10:15–10:45 (paso 30 → siguiente 10:45–11:15).
    assert {"start": "10:15", "end": "10:45"} in slots


def test_compute_jump_skips_scan_inside_busy_block():
    d = date(2025, 6, 1)
    day_open = dt(d, 8, 0)
    day_close = dt(d, 18, 0)
    busy = [(dt(d, 9, 0), dt(d, 12, 0))]  # sin buffer extra para simplificar
    duration = timedelta(minutes=30)
    buffer = timedelta(minutes=0)
    slots = compute_available_slots(
        day_open=day_open,
        day_close=day_close,
        service_duration=duration,
        service_buffer=buffer,
        busy_intervals=busy,
        slot_step=timedelta(minutes=15),
    )
    # No debe haber slots con inicio entre 9:00 y 12:00 (excl. salto)
    for s in slots:
        h, m = map(int, s["start"].split(":"))
        start = dt(d, h, m)
        assert not (dt(d, 9, 0) <= start < dt(d, 12, 0))


def test_compute_invalid_open_close_returns_empty():
    d = date(2025, 6, 1)
    assert (
        compute_available_slots(
            day_open=dt(d, 18, 0),
            day_close=dt(d, 8, 0),
            service_duration=timedelta(minutes=30),
            service_buffer=timedelta(minutes=15),
            busy_intervals=[],
            slot_step=timedelta(minutes=30),
        )
        == []
    )


def test_compute_last_slot_respects_close_even_if_step_would_go_over():
    d = date(2025, 6, 1)
    day_open = dt(d, 16, 0)
    day_close = dt(d, 17, 0)
    slots = compute_available_slots(
        day_open=day_open,
        day_close=day_close,
        service_duration=timedelta(minutes=45),
        service_buffer=timedelta(minutes=15),
        busy_intervals=[],
        slot_step=timedelta(minutes=30),
    )
    # Solo cabe un inicio a las 16:00 (termina servicio 16:45, P termina 17:00)
    assert slots == [{"start": "16:00", "end": "16:45"}]


def test_compute_t_total_past_close_yields_no_slot():
    """Si P_end > day_close, no hay slot aunque el servicio solo llegue al cierre."""
    d = date(2025, 6, 1)
    day_open = dt(d, 16, 30)
    day_close = dt(d, 17, 0)
    slots = compute_available_slots(
        day_open=day_open,
        day_close=day_close,
        service_duration=timedelta(minutes=20),
        service_buffer=timedelta(minutes=15),
        busy_intervals=[],
        slot_step=timedelta(minutes=5),
    )
    # 16:30 + 35 min > 17:00
    assert slots == []


@pytest.fixture()
def slot_app(tmp_path):
    app = create_app()
    db_path = tmp_path / "slots.db"
    app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_path}",
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-bytes-long",
    )
    with app.app_context():
        db.create_all()
    yield app


def _register_and_seed(slot_app, *, email: str | None = None):
    if email is None:
        email = f"owner-{uuid.uuid4().hex[:8]}@example.com"
    client = slot_app.test_client()
    reg = {
        "tenant_name": "Slot Tenant",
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
    assert r.status_code == 201
    data = r.get_json()
    tenant_id = uuid.UUID(data["tenant_id"])
    user_id = uuid.UUID(data["user_id"])
    token = client.post(
        "/api/v1/auth/login",
        data=json.dumps({"email": email, "password": "secretpass1"}),
        content_type="application/json",
    ).get_json()["access_token"]
    return client, tenant_id, user_id, token


def test_calculate_available_slots_integration(slot_app):
    """Reserva real en BD: el buffer del servicio de la cita ensancha el bloqueo."""
    _, tenant_id, user_id, token = _register_and_seed(slot_app)
    client = slot_app.test_client()
    br = client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
        data=json.dumps({"name": "Centro"}),
        content_type="application/json",
    )
    branch_id = uuid.UUID(br.get_json()["id"])
    sv = client.post(
        "/api/v1/inventory/services",
        headers={"Authorization": f"Bearer {token}"},
        data=json.dumps(
            {
                "branch_id": str(branch_id),
                "name": "Corte",
                "price": 20000,
                "duration_minutes": 60,
                "buffer_minutes": 15,
            }
        ),
        content_type="application/json",
    )
    service_id = uuid.UUID(sv.get_json()["id"])

    d = date(2025, 7, 10)
    with slot_app.app_context():
        branch = db.session.get(Branch, branch_id)
        branch.opens_at = datetime(2000, 1, 1, 9, 0).time()
        branch.closes_at = datetime(2000, 1, 1, 13, 0).time()
        db.session.commit()

        svc_row = db.session.get(Service, service_id)
        booking = Booking(
            tenant_id=tenant_id,
            service_id=service_id,
            client_id=user_id,
            start_time=datetime(d.year, d.month, d.day, 10, 0, tzinfo=UTC),
            end_time=datetime(d.year, d.month, d.day, 11, 0, tzinfo=UTC),
            status=BookingStatus.CONFIRMED.value,
        )
        db.session.add(booking)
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

    # Bloqueo 10:00–11:15; servicio solicitado 60+15 => T_total 75 min; 9:00 slot P=[9:00,10:15) traslapa
    assert {"start": "09:00", "end": "10:00"} not in slots
    assert any(s["start"] == "11:15" and s["end"] == "12:15" for s in slots)


def test_cancelled_booking_does_not_block(slot_app):
    _, tenant_id, user_id, token = _register_and_seed(slot_app)
    client = slot_app.test_client()
    br = client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
        data=json.dumps({"name": "Sede"}),
        content_type="application/json",
    )
    branch_id = uuid.UUID(br.get_json()["id"])
    sv = client.post(
        "/api/v1/inventory/services",
        headers={"Authorization": f"Bearer {token}"},
        data=json.dumps(
            {
                "branch_id": str(branch_id),
                "name": "Barba",
                "price": 10000,
                "duration_minutes": 30,
                "buffer_minutes": 0,
            }
        ),
        content_type="application/json",
    )
    service_id = uuid.UUID(sv.get_json()["id"])
    d = date(2025, 7, 11)
    with slot_app.app_context():
        branch = db.session.get(Branch, branch_id)
        branch.opens_at = datetime(2000, 1, 1, 8, 0).time()
        branch.closes_at = datetime(2000, 1, 1, 10, 0).time()
        db.session.commit()

        b = Booking(
            tenant_id=tenant_id,
            service_id=service_id,
            client_id=user_id,
            start_time=datetime(d.year, d.month, d.day, 8, 30, tzinfo=UTC),
            end_time=datetime(d.year, d.month, d.day, 9, 0, tzinfo=UTC),
            status=BookingStatus.CANCELLED.value,
        )
        db.session.add(b)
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
    assert {"start": "08:30", "end": "09:00"} in slots


def test_calculate_available_slots_wrong_tenant_raises(slot_app):
    _, tenant_id, user_id, token = _register_and_seed(slot_app)
    client = slot_app.test_client()
    br = client.post(
        "/api/v1/inventory/branches",
        headers={"Authorization": f"Bearer {token}"},
        data=json.dumps({"name": "X"}),
        content_type="application/json",
    )
    branch_id = uuid.UUID(br.get_json()["id"])
    sv = client.post(
        "/api/v1/inventory/services",
        headers={"Authorization": f"Bearer {token}"},
        data=json.dumps(
            {
                "branch_id": str(branch_id),
                "name": "Y",
                "price": 1,
                "duration_minutes": 15,
                "buffer_minutes": 0,
            }
        ),
        content_type="application/json",
    )
    service_id = uuid.UUID(sv.get_json()["id"])
    other = uuid.uuid4()
    with slot_app.app_context():
        with pytest.raises(ValueError, match="Sucursal"):
            calculate_available_slots(
                db.session,
                tenant_id=other,
                target_date=date(2025, 7, 12),
                branch_id=branch_id,
                service_id=service_id,
                tz=UTC,
            )
