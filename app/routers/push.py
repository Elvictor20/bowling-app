from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import auth, database, models, push

router = APIRouter(prefix="/api/push", tags=["push"])


class SubscriptionKeys(BaseModel):
    p256dh: str = Field(min_length=10, max_length=200)
    auth: str = Field(min_length=10, max_length=100)


class SubscriptionIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=1000, pattern=r"^https://")
    keys: SubscriptionKeys
    user_agent: Optional[str] = Field(default=None, max_length=300)


class Unsubscribe(BaseModel):
    endpoint: str


class Resubscribe(BaseModel):
    old_endpoint: str
    subscription: SubscriptionIn


@router.get("/config")
def push_config():
    """Clave pública para suscribirse (o enabled=false si el servidor no tiene claves VAPID)."""
    return {"enabled": push.push_enabled(), "public_key": push.VAPID_PUBLIC_KEY or None}


def _save(db: Session, user_id: int, sub: SubscriptionIn):
    row = db.query(models.PushSubscription).filter(models.PushSubscription.endpoint == sub.endpoint).first()
    if row is None:
        row = models.PushSubscription(endpoint=sub.endpoint)
        db.add(row)
    # Un mismo navegador puede pasar a ser de otro usuario si alguien cambia de cuenta
    row.user_id, row.p256dh, row.auth, row.user_agent = user_id, sub.keys.p256dh, sub.keys.auth, sub.user_agent
    db.commit()


@router.post("/subscriptions")
def subscribe(sub: SubscriptionIn, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    if not push.push_enabled():
        raise HTTPException(status_code=503, detail="Las notificaciones no están configuradas en el servidor")
    _save(db, current_user.id, sub)
    return {"devices": db.query(models.PushSubscription).filter(models.PushSubscription.user_id == current_user.id).count()}


@router.delete("/subscriptions")
def unsubscribe(data: Unsubscribe, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    db.query(models.PushSubscription).filter(models.PushSubscription.endpoint == data.endpoint,
                                             models.PushSubscription.user_id == current_user.id).delete()
    db.commit()
    return {"ok": True}


@router.post("/resubscribe")
def resubscribe(data: Resubscribe, db: Session = Depends(database.get_db)):
    """El navegador renueva la suscripción por su cuenta (sin sesión): se cambia la antigua por la nueva."""
    old = db.query(models.PushSubscription).filter(models.PushSubscription.endpoint == data.old_endpoint).first()
    if old is None:
        raise HTTPException(status_code=404, detail="Suscripción no encontrada")
    user_id = old.user_id
    db.delete(old)
    db.commit()
    _save(db, user_id, data.subscription)
    return {"ok": True}


@router.get("/settings")
def get_settings(current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    values = push.get_settings(current_user.id, db)
    return {
        "types": [{"id": t, "icon": icon, "label": label, "description": desc, "enabled": values[t]}
                  for t, icon, label, desc in push.TYPES],
        "devices": db.query(models.PushSubscription).filter(models.PushSubscription.user_id == current_user.id).count(),
    }


@router.put("/settings")
def put_settings(changes: Dict[str, bool], current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    unknown = set(changes) - set(push.TYPE_IDS)
    if unknown:
        raise HTTPException(status_code=422, detail=f"Tipos de aviso desconocidos: {', '.join(sorted(unknown))}")
    return push.set_settings(current_user.id, changes, db)


@router.post("/test")
def send_test(current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    if not push.push_enabled():
        raise HTTPException(status_code=503, detail="Las notificaciones no están configuradas en el servidor")
    if not db.query(models.PushSubscription).filter(models.PushSubscription.user_id == current_user.id).count():
        raise HTTPException(status_code=400, detail="No tienes ningún dispositivo con las notificaciones activadas")
    result = push.notify(db, [{"user_id": current_user.id, "type": "test", "url": "/profile", "tag": "test",
                               "title": "🎳 ¡Funciona!", "body": f"Hola, {current_user.full_name}: así te llegarán los avisos de BowlingClub."}],
                         respect_settings=False)
    return result
