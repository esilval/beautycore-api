"""Rutas HTTP del dominio booking (boilerplate)."""

from flask import jsonify

from src.modules.booking import booking_bp


@booking_bp.get("/status")
def booking_module_status():
    """Indica que el módulo está montado; la API de citas se ampliará después."""
    return jsonify(module="booking", status="ok")
