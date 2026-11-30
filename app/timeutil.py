"""Fechas: la base de datos guarda la hora en UTC sin zona; aquí se pasa a la hora local de la bolera."""
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

APP_TIMEZONE = ZoneInfo(os.getenv("APP_TIMEZONE", "Europe/Madrid"))


def to_local(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(APP_TIMEZONE)


def night_key(dt: datetime):
    """Fecha de la «noche» (de 6:00 a 6:00): una partida a las 00:30 cuenta para la noche anterior."""
    return (to_local(dt) - timedelta(hours=6)).date()


def iso_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
