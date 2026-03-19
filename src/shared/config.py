import os
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or SECRET_KEY
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRATION_SECONDS = int(os.environ.get("JWT_EXPIRATION_SECONDS", str(7 * 24 * 3600)))
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "SQLALCHEMY_DATABASE_URI",
        f"sqlite:///{_BASE_DIR / 'dev.db'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    DISPLAY_TIMEZONE = os.environ.get("DISPLAY_TIMEZONE", "America/Bogota")
