"""Reservas y disponibilidad."""

from flask import Blueprint

booking_bp = Blueprint("booking", __name__, url_prefix="/api/v1/booking")

from src.modules.booking import routes  # noqa: E402, F401
