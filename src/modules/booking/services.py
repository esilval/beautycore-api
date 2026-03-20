"""Lógica de reservas: disponibilidad por sustracción de intervalos."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.modules.booking.models import Booking, BookingStatus
from src.modules.inventory.models import Branch, Service


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def intervals_overlap_half_open(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """Traslape de intervalos semiabiertos [start, end): equivalente a max(s1,s2) < min(e1,e2) con fin exclusivo."""
    a_start, a_end = _as_utc(a_start), _as_utc(a_end)
    b_start, b_end = _as_utc(b_start), _as_utc(b_end)
    return a_start < b_end and b_start < a_end


def compute_available_slots(
    *,
    day_open: datetime,
    day_close: datetime,
    service_duration: timedelta,
    service_buffer: timedelta,
    busy_intervals: Sequence[tuple[datetime, datetime]],
    slot_step: timedelta,
    earliest_start: datetime | None = None,
) -> list[dict[str, str]]:
    """
    Núcleo puro del barrido (spec available_slots.md).

    - Ventana candidata: P = [t, t + duration + buffer) (T_total).
    - Slot válido si P no traslapa ningún ocupado y t + duration <= day_close
      y t + T_total <= day_close (el buffer cabe dentro del horario).
    - Tras colisión: t salta al fin del intervalo ocupado (fin exclusivo = start+buffer citado).
    - Salida: start/end en HH:MM del servicio visible (sin buffer en end).
    - ``earliest_start``: no se ofrecen slots con inicio antes de este instante (p. ej. "ahora").
    """
    day_open_utc = _as_utc(day_open)
    day_close_utc = _as_utc(day_close)
    if day_open_utc >= day_close_utc:
        return []

    earliest_start_utc = _as_utc(earliest_start) if earliest_start is not None else None

    t_total = service_duration + service_buffer
    busy_sorted = sorted(
        ((_as_utc(s), _as_utc(e)) for s, e in busy_intervals),
        key=lambda x: x[0],
    )

    slots: list[dict[str, str]] = []
    t = day_open_utc
    if earliest_start_utc is not None and t < earliest_start_utc:
        t = earliest_start_utc

    max_steps = 10_000
    steps = 0

    while t + service_duration <= day_close_utc and steps < max_steps:
        steps += 1
        p_end = t + t_total

        if p_end > day_close_utc:
            break

        collision_end: datetime | None = None
        for b_start, b_end in busy_sorted:
            if intervals_overlap_half_open(t, p_end, b_start, b_end):
                collision_end = b_end
                break

        if collision_end is not None:
            t = collision_end
            if earliest_start_utc is not None and t < earliest_start_utc:
                t = earliest_start_utc
            continue

        slots.append(
            {
                "start": t.strftime("%H:%M"),
                "end": (t + service_duration).strftime("%H:%M"),
            }
        )
        t = t + slot_step

    return slots


def _branch_hours_for_date(branch: Branch, target_date: date, tz: tzinfo) -> tuple[datetime, datetime]:
    open_t = branch.opens_at or time(8, 0)
    close_t = branch.closes_at or time(20, 0)
    day_open = datetime.combine(target_date, open_t, tzinfo=tz)
    day_close = datetime.combine(target_date, close_t, tzinfo=tz)
    return day_open, day_close


def _busy_intervals_for_branch_day(
    session: Session,
    *,
    tenant_id: uuid.UUID,
    branch_id: uuid.UUID,
    day_start: datetime,
    day_end: datetime,
) -> list[tuple[datetime, datetime]]:
    stmt = (
        select(Booking, Service)
        .join(Service, Booking.service_id == Service.id)
        .where(
            Booking.tenant_id == tenant_id,
            Service.branch_id == branch_id,
            Booking.status != BookingStatus.CANCELLED.value,
            Booking.start_time >= day_start,
            Booking.start_time < day_end,
        )
    )
    rows = session.execute(stmt).all()
    out: list[tuple[datetime, datetime]] = []
    for booking, svc in rows:
        buf = timedelta(minutes=svc.buffer_minutes)
        b_start = booking.start_time
        b_end = booking.end_time + buf
        out.append((b_start, b_end))
    return out


def calculate_available_slots(
    session: Session,
    *,
    tenant_id: uuid.UUID,
    target_date: date,
    branch_id: uuid.UUID,
    service_id: uuid.UUID,
    slot_step_minutes: int = 5,
    tz: tzinfo = timezone.utc,
    reference_now: datetime | None = None,
) -> list[dict[str, str]]:
    """
    Entrada: fecha, sucursal, servicio. Usa horario de la sucursal (o 08:00–20:00 si es null).
    Intervalo ocupado por cita R: [R.start_time, R.end_time + buffer(servicio de R)).

    Si ``reference_now`` está definido (p. ej. ``datetime.now(tz)``): para fechas pasadas
    respecto a ese instante en ``tz`` retorna lista vacía; para el mismo día calendario
    en ``tz`` no se devuelven slots anteriores a ese instante.
    """
    branch = session.get(Branch, branch_id)
    if branch is None or branch.tenant_id != tenant_id:
        raise ValueError("Sucursal no encontrada o no pertenece al tenant")

    service = session.get(Service, service_id)
    if service is None or service.tenant_id != tenant_id or service.branch_id != branch_id:
        raise ValueError("Servicio no encontrado o no pertenece a la sucursal")

    day_open, day_close = _branch_hours_for_date(branch, target_date, tz)
    day_start = datetime.combine(target_date, time.min, tzinfo=tz)
    day_end = day_start + timedelta(days=1)

    earliest: datetime | None = None
    if reference_now is not None:
        rn = reference_now if reference_now.tzinfo is not None else reference_now.replace(tzinfo=tz)
        rn_local = rn.astimezone(tz)
        if target_date < rn_local.date():
            return []
        if target_date == rn_local.date():
            earliest = rn_local

    busy = _busy_intervals_for_branch_day(
        session,
        tenant_id=tenant_id,
        branch_id=branch_id,
        day_start=day_start,
        day_end=day_end,
    )

    duration = timedelta(minutes=service.duration_minutes)
    buffer = timedelta(minutes=service.buffer_minutes)
    step = timedelta(minutes=slot_step_minutes)

    return compute_available_slots(
        day_open=day_open,
        day_close=day_close,
        service_duration=duration,
        service_buffer=buffer,
        busy_intervals=busy,
        slot_step=step,
        earliest_start=earliest,
    )
