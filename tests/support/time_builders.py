"""Constructores de fecha/hora para tests del dominio booking (puerto de tiempo explícito)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

UTC = timezone.utc


def wall(d: date, hour: int, minute: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, hour, minute, tzinfo=UTC)
