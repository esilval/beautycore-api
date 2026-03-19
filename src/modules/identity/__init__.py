from flask import Blueprint

identity_bp = Blueprint("identity", __name__, url_prefix="/api/v1")

from src.modules.identity import routes  # noqa: E402, F401
