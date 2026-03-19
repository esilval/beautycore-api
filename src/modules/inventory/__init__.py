"""Inventario: sucursales y servicios."""

from flask import Blueprint

inventory_bp = Blueprint("inventory", __name__, url_prefix="/api/v1/inventory")

from src.modules.inventory import routes  # noqa: E402, F401
