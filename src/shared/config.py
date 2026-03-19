import os
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "SQLALCHEMY_DATABASE_URI",
        f"sqlite:///{_BASE_DIR / 'dev.db'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    DISPLAY_TIMEZONE = os.environ.get("DISPLAY_TIMEZONE", "America/Bogota")
