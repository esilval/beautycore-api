"""Rutas HTTP del blueprint booking que no ejercitan aún el motor de slots."""

import pytest


@pytest.fixture()
def client(flask_app):
    return flask_app.test_client()


def test_booking_module_status(client):
    r = client.get("/api/v1/booking/status")
    assert r.status_code == 200
    assert r.get_json()["module"] == "booking"
