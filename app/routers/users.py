from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from .. import models, schemas, auth, database, themes
from .auth import require_emails, start_password_reset
from ..achievements import achievements_payload, notice
from ..users_lookup import username_taken
from typing import List
from sqlalchemy import func, or_

router = APIRouter(prefix="/api/users", tags=["users"])

def _totals(user_id: int, db: Session):
    return db.query(
        func.count(models.GameScore.id).label("games_played"),
        func.sum(models.GameScore.score).label("total_score"),
        func.sum(models.GameScore.strikes).label("total_strikes"),
        func.sum(models.GameScore.spares).label("total_spares"),
    ).filter(models.GameScore.user_id == user_id).first()


@router.get("/me", response_model=schemas.UserStats)
def get_user_me(current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    # Calculate stats
    stats = db.query(
        func.sum(models.GameScore.score).label("total_score"),
        func.sum(models.GameScore.strikes).label("total_strikes"),
        func.sum(models.GameScore.spares).label("total_spares")
    ).filter(models.GameScore.user_id == current_user.id).first()

    nicknames = [n.nickname for n in current_user.nicknames]

    return schemas.UserStats(
        id=current_user.id,
        email=current_user.email,
        username=current_user.username,
        full_name=current_user.full_name,
        phone_number=current_user.phone_number,
        created_at=current_user.created_at,
        total_score=stats.total_score or 0,
        total_strikes=stats.total_strikes or 0,
        total_spares=stats.total_spares or 0,
        nicknames=nicknames
    )

def _theme_of(user_id: int, db: Session) -> str:
    pref = db.get(models.UserPreference, user_id)
    return pref.theme if pref and themes.valid(pref.theme) else themes.DEFAULT_THEME


def _theme_cookie(response: Response, theme_id: str):
    response.set_cookie(themes.COOKIE, theme_id, max_age=5 * 365 * 24 * 3600, samesite="lax", path="/")


@router.get("/search", response_model=List[schemas.DuelUser])
def search_users(q: str = "", current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    """Busca usuarios por nombre de usuario o nombre (al menos 2 letras). Solo devuelve usuario y nombre."""
    q = q.strip().lstrip("@").lower()
    if len(q) < 2:
        return []
    like = f"%{q}%"
    users = (db.query(models.User)
             .filter(or_(func.lower(models.User.username).like(like), func.lower(models.User.full_name).like(like)))
             .order_by(func.lower(models.User.username)).limit(20).all())
    users.sort(key=lambda u: (not u.username.lower().startswith(q), u.username.lower()))
    return [{"id": u.id, "username": u.username, "full_name": u.full_name} for u in users[:10]]


@router.get("/me/theme")
def get_my_theme(response: Response, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    """Estilo elegido por el usuario y la lista de estilos que hay."""
    theme_id = _theme_of(current_user.id, db)
    _theme_cookie(response, theme_id)
    return {"theme": theme_id, "themes": themes.public_list()}


@router.put("/me/theme")
def put_my_theme(data: schemas.ThemeChoice, response: Response, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    pref = db.get(models.UserPreference, current_user.id) or models.UserPreference(user_id=current_user.id)
    pref.theme = data.theme
    db.add(pref)
    db.commit()
    _theme_cookie(response, data.theme)
    return {"theme": data.theme, "themes": themes.public_list()}


def achievements_page(user: models.User, db: Session) -> dict:
    items = achievements_payload(user.id, db)
    return {"user": {"id": user.id, "full_name": user.full_name, "username": user.username},
            "unlocked": sum(1 for a in items if a["unlocked"]), "total": len(items), "achievements": items}

@router.get("/me/achievements", response_model=schemas.AchievementsPage)
def get_my_achievements(current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    return achievements_page(current_user, db)

@router.get("/me/achievements/unseen", response_model=List[schemas.AchievementNotice])
def get_unseen_achievements(current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    """Logros conseguidos que el usuario aún no ha visto; al pedirlos quedan como vistos."""
    rows = (db.query(models.UserAchievement)
            .filter(models.UserAchievement.user_id == current_user.id, models.UserAchievement.notified.is_(False))
            .order_by(models.UserAchievement.unlocked_at, models.UserAchievement.level).all())
    out = [notice(r) for r in rows]
    for r in rows:
        r.notified = True
    db.commit()
    return out

@router.get("/{user_id}/achievements", response_model=schemas.AchievementsPage)
def get_user_achievements(user_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    """Logros de cualquier jugador."""
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Jugador no encontrado")
    return achievements_page(user, db)

@router.patch("/me", response_model=schemas.UserUpdateResponse)
def update_user_me(data: schemas.UserUpdate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    if data.username and data.username != current_user.username:
        if username_taken(db, data.username, except_id=current_user.id):
            raise HTTPException(status_code=400, detail="Ese nombre de usuario ya está en uso")
        current_user.username = data.username

    if data.email and data.email != current_user.email:
        # El correo sirve para entrar y para recuperar la contraseña: pedimos la actual para cambiarlo
        if not data.current_password or not auth.verify_password(data.current_password, current_user.password_hash):
            raise HTTPException(status_code=400, detail="Para cambiar el correo escribe tu contraseña actual")
        if db.query(models.User).filter(models.User.email == data.email).first():
            raise HTTPException(status_code=400, detail="Ese correo ya está registrado")
        current_user.email = data.email
        # Un enlace de recuperación pedido para el correo anterior deja de valer
        current_user.reset_token = None
        current_user.reset_token_expires_at = None

    if data.full_name is not None:
        current_user.full_name = data.full_name
    if data.phone_number is not None:
        current_user.phone_number = data.phone_number or None

    db.commit()
    db.refresh(current_user)
    token = auth.token_for(current_user)
    return schemas.UserUpdateResponse(
        id=current_user.id, email=current_user.email, username=current_user.username,
        full_name=current_user.full_name, phone_number=current_user.phone_number,
        created_at=current_user.created_at, access_token=token,
    )

@router.post("/me/password-reset")
def request_my_password_reset(background_tasks: BackgroundTasks, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    """Envía al correo del usuario el mismo enlace que «¿Has olvidado tu contraseña?»."""
    require_emails()
    if not start_password_reset(current_user, background_tasks, db):
        raise HTTPException(status_code=429, detail="Ya te hemos enviado un enlace hace menos de un minuto. Revisa tu correo (también la carpeta de spam).")
    return {"message": f"Te hemos enviado un enlace a {current_user.email} para cambiar la contraseña. Caduca en 20 minutos."}


@router.get("/{user_id}", response_model=schemas.PublicUser)
def get_user_profile(user_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    """Perfil de cualquier jugador: usuario, nombre, totales y motes (nunca el correo ni el teléfono)."""
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Jugador no encontrado")
    t = _totals(user.id, db)
    return schemas.PublicUser(
        id=user.id, username=user.username, full_name=user.full_name, created_at=user.created_at,
        games_played=t.games_played or 0, total_score=t.total_score or 0,
        total_strikes=t.total_strikes or 0, total_spares=t.total_spares or 0,
        nicknames=[n.nickname for n in user.nicknames],
    )
