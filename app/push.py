"""Notificaciones push (Web Push con claves VAPID).

Funciona en Android (Chrome, Firefox, Edge…) y en iPhone/iPad con iOS 16.4 o posterior,
siempre que en el iPhone la web se haya añadido a la pantalla de inicio y se abra desde ahí.

Para activarlo hay que generar un par de claves una vez:
    python -m app.push
y poner las tres líneas que imprime en el .env del servidor.
"""
import base64
import json
import logging
import os

from sqlalchemy.orm import Session, sessionmaker

from . import models

logger = logging.getLogger(__name__)

VAPID_PUBLIC_KEY = os.getenv("VAPID_PUBLIC_KEY", "").strip()
VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY", "").strip()
_app_url = os.getenv("APP_URL", "").strip()
# Apple exige un «sub» de contacto: mailto: o una URL https
VAPID_SUBJECT = os.getenv("VAPID_SUBJECT", "").strip() or (
    _app_url if _app_url.startswith("https://") else "mailto:" + (os.getenv("EMAILS_FROM", "").strip() or "admin@localhost"))

# Tipos de aviso que cada usuario puede activar o desactivar en su perfil
TYPES = [
    ("game", "🎳", "Partidas en las que juegas", "Cuando alguien apunta una partida tuya: tus puntos y tu puesto"),
    ("achievement", "🏅", "Logros", "Cuando consigues un logro en una partida que apunta otra persona"),
    ("ranking", "📈", "Adelantamientos", "Cuando alguien te adelanta en el top de una sala, o adelantas tú"),
    ("night", "👑", "Ganador de la noche", "Al acabar cada noche de bolos: quién ha ganado y en qué puesto quedaste"),
    ("record", "🏆", "Récord de la sala", "Cuando alguien bate el récord de puntuación de una sala"),
    ("nickname", "🏷️", "Motes", "Cuando te ponen un mote"),
    ("room", "🚪", "Salas y permisos", "Cuando te añaden a una sala o te cambian el rol"),
    ("schedule", "📅", "Próxima partida", "Cuando fijan, cambian o cancelan el día y la hora de la próxima partida"),
    ("reminder", "⏰", "Recordatorio", "El día de bolos de tus salas, 2 horas antes de la quedada"),
]
TYPE_IDS = [t[0] for t in TYPES]


def push_enabled() -> bool:
    return bool(VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY)


def get_settings(user_id: int, db: Session) -> dict:
    row = db.get(models.NotificationSettings, user_id)
    stored = (row.settings or {}) if row else {}
    return {t: bool(stored.get(t, True)) for t in TYPE_IDS}


def set_settings(user_id: int, changes: dict, db: Session) -> dict:
    row = db.get(models.NotificationSettings, user_id)
    current = dict(row.settings or {}) if row else {}
    current.update({k: bool(v) for k, v in changes.items() if k in TYPE_IDS})
    if row:
        row.settings = current
    else:
        db.add(models.NotificationSettings(user_id=user_id, settings=current))
    db.commit()
    return get_settings(user_id, db)


def deliver(subscription: dict, payload: dict, ttl: int = 12 * 3600):
    """Envía un aviso a un navegador. Devuelve el código HTTP del servicio push (201 = entregado)."""
    from pywebpush import WebPushException, webpush
    try:
        resp = webpush(subscription_info=subscription, data=json.dumps(payload, ensure_ascii=False),
                       vapid_private_key=VAPID_PRIVATE_KEY, vapid_claims={"sub": VAPID_SUBJECT},
                       ttl=ttl, timeout=10, headers={"Urgency": "normal"})
        return getattr(resp, "status_code", 201)
    except WebPushException as e:
        status = e.response.status_code if e.response is not None else None
        logger.warning("Push fallido (%s) a %s…: %s", status, subscription["endpoint"][:60], e)
        return status
    except Exception:
        logger.exception("Push fallido a %s…", subscription["endpoint"][:60])
        return None


def _send(bind, items) -> dict:
    """Envía los avisos y borra las suscripciones que el servicio push da por caducadas (404/410)."""
    sent, dead = 0, []
    for sub_id, info, payload in items:
        status = deliver(info, payload)
        if status in (404, 410):
            dead.append(sub_id)
        elif status and 200 <= status < 300:
            sent += 1
    if dead:
        db = sessionmaker(bind=bind)()
        try:
            db.query(models.PushSubscription).filter(models.PushSubscription.id.in_(dead)).delete(synchronize_session=False)
            db.commit()
        finally:
            db.close()
    return {"sent": sent, "failed": len(items) - sent, "removed": len(dead)}


def notify(db: Session, messages: list, background_tasks=None, respect_settings: bool = True):
    """Envía avisos a los dispositivos de cada usuario según sus preferencias.

    messages: [{"user_id", "type", "title", "body", "url", "tag"}]. Con background_tasks se
    envían después de responder a la petición; sin él, en el momento.
    """
    if not push_enabled() or not messages:
        return {"sent": 0, "failed": 0, "removed": 0}
    users = {m["user_id"] for m in messages}
    subs = db.query(models.PushSubscription).filter(models.PushSubscription.user_id.in_(users)).all()
    settings = {uid: get_settings(uid, db) for uid in users}
    items = []
    for m in messages:
        if respect_settings and not settings[m["user_id"]].get(m["type"], True):
            continue
        payload = {"title": m["title"], "body": m.get("body", ""), "url": m.get("url", "/rooms"),
                   "tag": m.get("tag"), "type": m["type"]}
        for s in subs:
            if s.user_id == m["user_id"]:
                items.append((s.id, {"endpoint": s.endpoint, "keys": {"p256dh": s.p256dh, "auth": s.auth}}, payload))
    if not items:
        return {"sent": 0, "failed": 0, "removed": 0}
    if background_tasks is not None:
        background_tasks.add_task(_send, db.get_bind(), items)
        return {"queued": len(items)}
    return _send(db.get_bind(), items)


def generate_keys():
    from cryptography.hazmat.primitives import serialization
    from py_vapid import Vapid
    v = Vapid()
    v.generate_keys()
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
    private = v.private_key.private_numbers().private_value.to_bytes(32, "big")
    public = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return b64(public), b64(private)


if __name__ == "__main__":
    pub, priv = generate_keys()
    print("# Claves para las notificaciones push: añádelas al .env del servidor y guárdalas bien.")
    print("# Si las cambias, cada móvil tendrá que volver a activar las notificaciones.")
    print(f"VAPID_PUBLIC_KEY={pub}")
    print(f"VAPID_PRIVATE_KEY={priv}")
    print("VAPID_SUBJECT=mailto:tu-correo@ejemplo.com")
