"""
Casos de estrés del algoritmo de disponibilidad (specs/tests_sprints.md).

Dominio puro: solo ``compute_available_slots`` (hexágono interior, sin BD ni HTTP).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from src.modules.booking.services import compute_available_slots

from tests.support.time_builders import UTC, wall

D = date(2025, 3, 10)


def test_agenda_vacia_todos_los_slots_posibles():
    """1. Agenda vacía: todos los slots desde apertura hasta cierre."""
    slots = compute_available_slots(
        day_open=wall(D, 8, 0),
        day_close=wall(D, 18, 0),
        service_duration=timedelta(hours=1),
        service_buffer=timedelta(0),
        busy_intervals=[],
        slot_step=timedelta(hours=1),
    )
    assert len(slots) == 10
    assert slots[0] == {"start": "08:00", "end": "09:00"}
    assert slots[-1] == {"start": "17:00", "end": "18:00"}


def test_cita_exacta_9_10_servicio_1h_no_slot_9_00():
    """2. Cita 09:00–10:00 y servicio 1 h: el slot que empieza a las 09:00 no debe existir."""
    busy = [(wall(D, 9, 0), wall(D, 10, 0))]
    slots = compute_available_slots(
        day_open=wall(D, 8, 0),
        day_close=wall(D, 12, 0),
        service_duration=timedelta(hours=1),
        service_buffer=timedelta(0),
        busy_intervals=busy,
        slot_step=timedelta(minutes=15),
    )
    assert {"start": "09:00", "end": "10:00"} not in slots
    assert {"start": "08:00", "end": "09:00"} in slots
    assert {"start": "10:00", "end": "11:00"} in slots


def test_respeto_buffer_siguiente_slot_10_15_o_despues():
    """3. Cita termina 10:00 con 15 min buffer → bloqueo hasta 10:15; siguiente hueco ≥ 10:15."""
    busy = [(wall(D, 9, 0), wall(D, 10, 15))]  # servicio 9-10 + 15 buffer
    slots = compute_available_slots(
        day_open=wall(D, 8, 0),
        day_close=wall(D, 13, 0),
        service_duration=timedelta(minutes=30),
        service_buffer=timedelta(0),
        busy_intervals=busy,
        slot_step=timedelta(minutes=15),
    )
    assert not any(s["start"] == "10:00" for s in slots)
    assert any(s["start"] == "10:15" for s in slots)
    for s in slots:
        assert not ("09:00" <= s["start"] < "10:15")


def test_cita_en_limite_cierre_no_slots_que_terminen_despues():
    """4. Ningún slot con fin de servicio después del cierre."""
    slots = compute_available_slots(
        day_open=wall(D, 8, 0),
        day_close=wall(D, 17, 0),
        service_duration=timedelta(minutes=45),
        service_buffer=timedelta(minutes=15),
        busy_intervals=[],
        slot_step=timedelta(minutes=15),
    )
    close = wall(D, 17, 0)
    for s in slots:
        eh, em = int(s["end"][:2]), int(s["end"][3:])
        end_dt = wall(D, eh, em)
        assert end_dt <= close


def test_colision_parcial_servicio_largo_vs_cita_corta_en_medio():
    """5. Servicio 2 h choca con hueco ocupado 15 min en medio del intervalo."""
    busy = [(wall(D, 10, 0), wall(D, 10, 15))]
    slots = compute_available_slots(
        day_open=wall(D, 8, 0),
        day_close=wall(D, 20, 0),
        service_duration=timedelta(hours=2),
        service_buffer=timedelta(0),
        busy_intervals=busy,
        slot_step=timedelta(minutes=30),
    )
    # 9:00–11:00 traslapa [10:00,10:15)
    assert {"start": "09:00", "end": "11:00"} not in slots
    # 10:00–12:00 también
    assert {"start": "10:00", "end": "12:00"} not in slots
    # Tras el salto a 10:15, el primer hueco con paso 30 es 10:15–12:15
    assert {"start": "10:15", "end": "12:15"} in slots


def test_no_ofrece_slots_antes_de_earliest_start():
    """Instrucción técnica: instantes pasados respecto a 'ahora' no se ofrecen."""
    earliest = wall(D, 10, 30)
    slots = compute_available_slots(
        day_open=wall(D, 8, 0),
        day_close=wall(D, 14, 0),
        service_duration=timedelta(minutes=30),
        service_buffer=timedelta(minutes=15),
        busy_intervals=[],
        slot_step=timedelta(minutes=30),
        earliest_start=earliest,
    )
    for s in slots:
        sh, sm = int(s["start"][:2]), int(s["start"][3:])
        assert wall(D, sh, sm) >= earliest


def test_freezegun_datetime_now_filtra_hoy():
    """Con tiempo congelado, ``datetime.now`` refleja el instante y se usa como earliest."""
    frozen = "2025-03-10 10:30:00+00:00"
    with freeze_time(frozen):
        now = datetime.now(UTC)
        assert now == datetime(2025, 3, 10, 10, 30, tzinfo=UTC)
        slots = compute_available_slots(
            day_open=wall(D, 8, 0),
            day_close=wall(D, 14, 0),
            service_duration=timedelta(minutes=30),
            service_buffer=timedelta(minutes=15),
            busy_intervals=[],
            slot_step=timedelta(minutes=30),
            earliest_start=now,
        )
    assert not any(s["start"] == "08:00" for s in slots)
    assert any(s["start"] == "10:30" for s in slots)
