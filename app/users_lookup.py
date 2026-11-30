"""El nombre de usuario no distingue mayúsculas: «Laura» y «laura» son la misma persona."""
from sqlalchemy import func
from sqlalchemy.orm import Session
from . import models


def by_username(db: Session, username: str):
    name = (username or "").strip().lstrip("@").lower()
    return db.query(models.User).filter(func.lower(models.User.username) == name).first() if name else None


def username_taken(db: Session, username: str, except_id: int = None) -> bool:
    user = by_username(db, username)
    return user is not None and user.id != except_id
