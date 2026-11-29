"""Billar: duelos entre dos equipos y sus partidas."""
import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import auth, database, models, schemas
from ..timeutil import APP_TIMEZONE

router = APIRouter(prefix="/api/duels", tags=["billar"])

FUTURE_MARGIN = datetime.timedelta(minutes=2)       # por si el reloj del móvil va un poco adelantado
OLDEST = datetime.datetime(2000, 1, 1)


def _utc_naive(value: datetime.datetime) -> datetime.datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=APP_TIMEZONE)
    return value.astimezone(datetime.timezone.utc).replace(tzinfo=None, second=0, microsecond=0)


def _user(u: models.User) -> dict:
    return {"id": u.id, "username": u.username, "full_name": u.full_name}


def _summary(duel: models.Duel) -> dict:
    wins = {"A": 0, "B": 0, "DRAW": 0}
    for g in duel.games:
        wins[g.result] += 1
    last = max((g.played_at for g in duel.games), default=None)
    return {
        "id": duel.id, "name": duel.name,
        "team_a": [_user(p.user) for p in duel.players if p.team == "A"],
        "team_b": [_user(p.user) for p in duel.players if p.team == "B"],
        "wins_a": wins["A"], "wins_b": wins["B"], "draws": wins["DRAW"],
        "games_played": len(duel.games), "last_played_at": last, "created_at": duel.created_at,
    }


def _get_duel(duel_id: int, user: models.User, db: Session) -> models.Duel:
    duel = db.get(models.Duel, duel_id)
    if not duel:
        raise HTTPException(status_code=404, detail="Ese duelo no existe")
    if duel.created_by != user.id and not any(p.user_id == user.id for p in duel.players):
        raise HTTPException(status_code=403, detail="No juegas en este duelo")
    return duel


def _detail(duel: models.Duel, db: Session) -> dict:
    names = {u.id: u.full_name for u in db.query(models.User).filter(models.User.id.in_({g.recorded_by for g in duel.games if g.recorded_by}))}
    games = sorted(duel.games, key=lambda g: (g.played_at, g.id), reverse=True)
    out = _summary(duel)
    out["games"] = [{"id": g.id, "result": g.result, "reason": g.reason, "played_at": g.played_at,
                     "recorded_by": names.get(g.recorded_by)} for g in games]
    return out


@router.get("", response_model=List[schemas.DuelSummary])
def list_duels(current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    """Duelos en los que juegas (o que has creado), con el más reciente primero."""
    mine = {p.duel_id for p in db.query(models.DuelPlayer).filter(models.DuelPlayer.user_id == current_user.id)}
    duels = db.query(models.Duel).filter(or_(models.Duel.id.in_(mine), models.Duel.created_by == current_user.id)).all()
    out = [_summary(d) for d in duels]
    out.sort(key=lambda d: d["last_played_at"] or d["created_at"], reverse=True)
    return out


@router.post("", response_model=schemas.DuelDetail)
def create_duel(data: schemas.DuelCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    ids = set(data.team_a) | set(data.team_b)
    found = {u.id for u in db.query(models.User).filter(models.User.id.in_(ids))}
    if found != ids:
        raise HTTPException(status_code=422, detail="Algún jugador no existe")
    duel = models.Duel(name=data.name, created_by=current_user.id)
    duel.players = [models.DuelPlayer(user_id=uid, team="A") for uid in data.team_a] + \
                   [models.DuelPlayer(user_id=uid, team="B") for uid in data.team_b]
    db.add(duel)
    db.commit()
    db.refresh(duel)
    return _detail(duel, db)


@router.get("/{duel_id}", response_model=schemas.DuelDetail)
def get_duel(duel_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    return _detail(_get_duel(duel_id, current_user, db), db)


@router.post("/{duel_id}/games", response_model=schemas.DuelDetail)
def add_game(duel_id: int, data: schemas.DuelGameCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    """Apunta una partida: quién ha ganado, cómo y cuándo (también fechas pasadas, nunca futuras)."""
    duel = _get_duel(duel_id, current_user, db)
    played_at = _utc_naive(data.played_at)
    if played_at > datetime.datetime.utcnow() + FUTURE_MARGIN:
        raise HTTPException(status_code=422, detail="Esa hora todavía no ha llegado: solo se pueden apuntar partidas ya jugadas")
    if played_at < OLDEST:
        raise HTTPException(status_code=422, detail="Esa fecha es demasiado antigua")
    db.add(models.DuelGame(duel_id=duel.id, result=data.result, reason=data.reason, played_at=played_at, recorded_by=current_user.id))
    db.commit()
    db.refresh(duel)
    return _detail(duel, db)


@router.delete("/{duel_id}/games/last", response_model=schemas.DuelDetail)
def delete_last_game(duel_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    """Borra la última partida que se apuntó (aunque su fecha sea antigua)."""
    duel = _get_duel(duel_id, current_user, db)
    last = db.query(models.DuelGame).filter(models.DuelGame.duel_id == duel.id).order_by(models.DuelGame.id.desc()).first()
    if not last:
        raise HTTPException(status_code=404, detail="Este duelo no tiene partidas")
    db.delete(last)
    db.commit()
    db.refresh(duel)
    return _detail(duel, db)
