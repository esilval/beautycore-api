"""Reglas de intervalo [start, end) y casos auxiliares de ``compute_available_slots``."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from src.modules.booking.services import compute_available_slots, intervals_overlap_half_open

from tests.support.time_builders import wall

D = date(2025, 6, 1)


@pytest.mark.parametrize(
    "a0,a1,b0,b1,expected",
    [
        (wall(D, 8), wall(D, 9), wall(D, 10), wall(D, 11), False),
        (wall(D, 8), wall(D, 9), wall(D, 9), wall(D, 10), False),
        (wall(D, 8), wall(D, 10), wall(D, 9), wall(D, 11), True),
        (wall(D, 8), wall(D, 12), wall(D, 9), wall(D, 10), True),
    ],
)
def test_intervals_overlap_half_open_matrix(a0, a1, b0, b1, expected):
    assert intervals_overlap_half_open(a0, a1, b0, b1) is expected
    assert (max(a0, b0) < min(a1, b1)) is expected


def test_salto_despues_de_bloque_no_deja_huecos_internos():
    busy = [(wall(D, 9, 0), wall(D, 12, 0))]
    slots = compute_available_slots(
        day_open=wall(D, 8, 0),
        day_close=wall(D, 18, 0),
        service_duration=timedelta(minutes=30),
        service_buffer=timedelta(0),
        busy_intervals=busy,
        slot_step=timedelta(minutes=15),
    )
    for s in slots:
        h, m = int(s["start"][:2]), int(s["start"][3:])
        start = wall(D, h, m)
        assert not (wall(D, 9, 0) <= start < wall(D, 12, 0))


def test_horario_invalido_apertura_mayor_que_cierre():
    assert (
        compute_available_slots(
            day_open=wall(D, 18, 0),
            day_close=wall(D, 8, 0),
            service_duration=timedelta(minutes=30),
            service_buffer=timedelta(minutes=15),
            busy_intervals=[],
            slot_step=timedelta(minutes=30),
        )
        == []
    )
