"""Qué avisos se mandan y cuándo. El envío está en push.py."""
import datetime as dt
import logging
from collections import defaultdict

from sqlalchemy.orm import Session, selectinload

from . import models
from .achievements import game_value
from .push import notify
from .timeutil import night_key, to_local

logger = logging.getLogger(__name__)

SESSION_GAP = dt.timedelta(minutes=90)   # sin partidas nuevas en 90 minutos, la noche se da por acabada
REMINDER_BEFORE = dt.timedelta(hours=2)  # el recordatorio sale 2 horas antes de la quedada
WEEKDAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre"]


def when_text(starts_at: dt.datetime, now: dt.datetime = None) -> str:
    """«hoy a las 20:30», «mañana a las 20:30», «el sábado a las 20:30» o «el sábado 12 de diciembre a las 20:30»."""
    local, today = to_local(starts_at), to_local(now or dt.datetime.utcnow()).date()
    days = (local.date() - today).days
    hour = local.strftime("%H:%M")
    if days == 0:
        day = "hoy"
    elif days == 1:
        day = "mañana"
    elif 1 < days < 7:
        day = f"el {WEEKDAYS[local.weekday()]}"
    else:
        day = f"el {WEEKDAYS[local.weekday()]} {local.day} de {MONTHS[local.month - 1]}"
    return f"{day} a las {hour}"


def _names(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " y " + names[-1]


def ranking_positions(games, exclude_game_id=None) -> dict:
    """Puesto de cada jugador en el top de Puntuación (empates comparten puesto)."""
    acc = defaultdict(list)
    for g in games:
        if g.id == exclude_game_id:
            continue
        for s in g.scores:
            acc[s.user_id].append(game_value(s.score, s.strikes, s.spares))
    table = sorted(((sum(v) / len(v), uid) for uid, v in acc.items()), reverse=True)
    pos = {}
    for i, (avg, uid) in enumerate(table):
        pos[uid] = pos[table[i - 1][1]] if i and table[i - 1][0] == avg else i + 1
    return pos


def game_saved(db: Session, game: models.Game, recorder: models.User, new_achievements: list,
               nicknames: list = (), background_tasks=None):
    """Avisos al guardar una partida. nicknames: [(user_id, mote)] puestos en esta partida."""
    room = db.get(models.Room, game.room_id)
    users = {u.id: u for u in db.query(models.User).join(models.RoomMember).filter(models.RoomMember.room_id == room.id)}
    name = lambda uid: users[uid].full_name if uid in users else "Alguien"
    url = f"/rooms/{room.id}"
    msgs = []

    # Puntos y puesto de cada jugador de la partida
    ranked = sorted(game.scores, key=lambda s: game_value(s.score, s.strikes, s.spares), reverse=True)
    for s in game.scores:
        if s.user_id == recorder.id:
            continue
        v = game_value(s.score, s.strikes, s.spares)
        rank = 1 + sum(1 for o in ranked if game_value(o.score, o.strikes, o.spares) > v)
        place = f" y quedaste {rank}.º de {len(ranked)}" if len(ranked) > 1 else ""
        msgs.append({"user_id": s.user_id, "type": "game", "url": url, "tag": f"game-{game.id}",
                     "title": f"🎳 Nueva partida en {room.name}",
                     "body": f"{recorder.full_name} ha apuntado una partida: hiciste {s.score} puntos{place}."})

    # Logros (quien guarda la partida ya los ve en pantalla)
    by_user = defaultdict(list)
    for n in new_achievements:
        if n["user_id"] != recorder.id:
            by_user[n["user_id"]].append(n)
    for uid, items in by_user.items():
        best = max(items, key=lambda n: (n["level"], n["max_level"]))
        label = best["title"] + (f" (nivel {best['level_name'].lower()})" if best.get("level_name") else "")
        more = f" y {len(items) - 1} más" if len(items) > 1 else ""
        msgs.append({"user_id": uid, "type": "achievement", "url": "/profile/achievements", "tag": f"ach-{game.id}",
                     "title": f"{best['icon']} ¡Logro desbloqueado!", "body": label + more})

    # Récord de la sala
    games = (db.query(models.Game).filter(models.Game.room_id == room.id)
             .options(selectinload(models.Game.scores)).order_by(models.Game.played_at, models.Game.id).all())
    previous = [s.score for g in games if g.id != game.id for s in g.scores]
    top = max(game.scores, key=lambda s: s.score)
    if previous and top.score > max(previous):
        for uid in users:
            if uid == recorder.id:
                continue
            mine = uid == top.user_id
            msgs.append({"user_id": uid, "type": "record", "url": url, "tag": f"record-{room.id}",
                         "title": f"🏆 {'¡Has batido el récord' if mine else 'Nuevo récord'} de {room.name}!",
                         "body": (f"{top.score} puntos" if mine else f"{name(top.user_id)} ha hecho {top.score} puntos")
                                 + f" (el récord anterior era {max(previous)})."})

    # Motes
    for uid, text in nicknames:
        if uid != recorder.id:
            msgs.append({"user_id": uid, "type": "nickname", "url": "/profile", "tag": f"nick-{game.id}",
                         "title": "🏷️ Tienes un mote nuevo",
                         "body": f"{recorder.full_name} te ha puesto «{text}» en {room.name}."})

    # Adelantamientos en el top de Puntuación (también a quien no ha jugado esta partida)
    before, after = ranking_positions(games, exclude_game_id=game.id), ranking_positions(games)
    for uid, a in after.items():
        b = before.get(uid)
        if uid == recorder.id or uid not in users or b is None or a == b:
            continue
        if a > b:
            passers = [name(v) for v, av in after.items() if av < a and (before.get(v) is None or before[v] > b)]
            if passers:
                msgs.append({"user_id": uid, "type": "ranking", "url": url, "tag": f"rank-{room.id}",
                             "title": f"📉 Te han adelantado en {room.name}",
                             "body": f"{_names(passers)} {'te ha' if len(passers) == 1 else 'te han'} adelantado. Ahora eres {a}.º."})
        else:
            passed = [name(v) for v, bv in before.items() if bv < b and after.get(v, 0) > a]
            if passed:
                msgs.append({"user_id": uid, "type": "ranking", "url": url, "tag": f"rank-{room.id}",
                             "title": f"📈 Subes al {a}.º puesto en {room.name}",
                             "body": f"Has adelantado a {_names(passed)}."})
    return notify(db, msgs, background_tasks)


def member_added(db, room, user, by, background_tasks=None):
    return notify(db, [{"user_id": user.id, "type": "room", "url": f"/rooms/{room.id}", "tag": f"room-{room.id}",
                        "title": f"🚪 Te han añadido a {room.name}",
                        "body": f"{by.full_name} te ha añadido a la sala. Ya puedes ver el ranking y las estadísticas."}],
                  background_tasks)


def role_changed(db, room, user, role, by, background_tasks=None):
    text = {
        "EDITOR": ("✏️ Ahora eres editor", "ya puedes apuntar partidas."),
        "VIEWER": ("👀 Ahora eres lector", "puedes ver la sala, pero no apuntar partidas."),
        "OWNER": ("👑 Ahora eres propietario", "puedes invitar a gente y cambiar los permisos."),
    }[role]
    return notify(db, [{"user_id": user.id, "type": "room", "url": f"/rooms/{room.id}", "tag": f"room-{room.id}",
                        "title": f"{text[0]} en {room.name}", "body": f"{by.full_name} ha cambiado tu rol: {text[1]}"}],
                  background_tasks)


def scheduled_game_set(db, room, game, by, change: str, background_tasks=None):
    """Aviso a la sala (menos a quien la fija) de que hay partida, de que cambia o de que se cancela.

    change: «new», «moved» (cambia el día, la hora o el sitio) o «canceled».
    """
    when = when_text(game.starts_at)
    place = f" · {game.place}" if game.place else ""
    if change == "canceled":
        title, body = f"❌ Cancelada la partida de {when}", f"{by.full_name} ha cancelado la partida de {room.name}."
    elif change == "moved":
        title, body = f"🔁 Cambio: bolos {when}", f"{by.full_name} ha cambiado la partida de {room.name}{place}."
    else:
        title, body = f"📅 Bolos {when}", f"{by.full_name} ha fijado la próxima partida de {room.name}{place}."
    members = [m.user_id for m in db.query(models.RoomMember).filter(models.RoomMember.room_id == room.id)]
    return notify(db, [{"user_id": uid, "type": "schedule", "url": f"/rooms/{room.id}", "tag": f"schedule-{room.id}",
                        "title": title, "body": body} for uid in members if uid != by.id], background_tasks)


# ---------- tareas programadas ----------
def announce_nights(db: Session, now: dt.datetime) -> int:
    """Anuncia el ganador de cada noche cuando lleva 90 minutos sin partidas nuevas."""
    first_run = db.query(models.NightAnnouncement).first() is None
    recent = now - dt.timedelta(days=3)
    games = (db.query(models.Game).options(selectinload(models.Game.scores))
             .order_by(models.Game.played_at, models.Game.id).all())
    nights = defaultdict(list)
    for g in games:
        nights[(g.room_id, night_key(g.played_at))].append(g)
    done = {(a.room_id, a.night_date) for a in db.query(models.NightAnnouncement)}
    msgs, announced = [], 0
    for (room_id, night), gs in nights.items():
        last = max(g.played_at for g in gs)
        if (room_id, night) in done or now - last < SESSION_GAP:
            continue
        db.add(models.NightAnnouncement(room_id=room_id, night_date=night))
        # La primera vez solo se marcan las noches pasadas, sin avisar
        if first_run or last < recent:
            continue
        acc = defaultdict(list)
        for g in gs:
            for s in g.scores:
                acc[s.user_id].append(game_value(s.score, s.strikes, s.spares))
        if len(acc) < 2:
            continue
        room = db.get(models.Room, room_id)
        table = sorted(((sum(v) / len(v), uid) for uid, v in acc.items()), reverse=True)
        best = table[0][0]
        winners = [uid for avg, uid in table if avg == best]
        names = {u.id: u.full_name for u in db.query(models.User).filter(models.User.id.in_(acc))}
        win_label = _names([names[u] for u in winners])
        day = WEEKDAYS[night.weekday()]
        for avg, uid in table:
            rank = 1 + sum(1 for a2, _ in table if a2 > avg)
            if uid in winners:
                avg_txt = f"{avg:.1f}".replace(".", ",")
                title, body = f"👑 ¡Has ganado la noche en {room.name}!", f"Puntuación media de {avg_txt} en {len(gs)} {'partida' if len(gs) == 1 else 'partidas'}."
            else:
                title = f"👑 {win_label} {'gana' if len(winners) == 1 else 'ganan'} la noche en {room.name}"
                body = f"Tú quedaste {rank}.º de {len(table)} el {day}."
            msgs.append({"user_id": uid, "type": "night", "url": f"/rooms/{room_id}", "tag": f"night-{room_id}-{night}",
                         "title": title, "body": body})
        announced += 1
    db.commit()
    notify(db, msgs)
    return announced


def send_reminders(db: Session, now: dt.datetime) -> int:
    """El día de bolos de cada sala, 2 horas antes de la quedada (si el servidor estaba apagado, hasta la hora)."""
    local = to_local(now)
    sent = 0
    for rs in db.query(models.RoomSettings).filter(models.RoomSettings.weekday == local.weekday()):
        if not rs.time or rs.last_reminder_date == local.date():
            continue
        h, m = map(int, rs.time.split(":"))
        meet = local.replace(hour=h, minute=m, second=0, microsecond=0)
        if not (meet - REMINDER_BEFORE <= local < meet):
            continue
        rs.last_reminder_date = local.date()
        planned = db.get(models.ScheduledGame, rs.room_id)
        if planned and to_local(planned.starts_at).date() == local.date():
            continue        # ese día ya hay partida fijada: el recordatorio lo manda ella, con su hora
        room = db.get(models.Room, rs.room_id)
        members = [m.user_id for m in db.query(models.RoomMember).filter(models.RoomMember.room_id == room.id)]
        notify(db, [{"user_id": uid, "type": "reminder", "url": f"/rooms/{room.id}", "tag": f"reminder-{room.id}",
                     "title": "⏰ Hoy toca bolos", "body": f"{room.name} · a las {rs.time}. ¡Nos vemos en la bolera!"}
                    for uid in members])
        sent += 1
    db.commit()
    return sent


def send_game_reminders(db: Session, now: dt.datetime) -> int:
    """2 horas antes de cada partida fijada (si el servidor estaba apagado, hasta la hora de empezar)."""
    sent = 0
    due = db.query(models.ScheduledGame).filter(models.ScheduledGame.reminder_sent.is_(False),
                                                models.ScheduledGame.starts_at > now,
                                                models.ScheduledGame.starts_at <= now + REMINDER_BEFORE)
    for game in due:
        game.reminder_sent = True
        room = db.get(models.Room, game.room_id)
        members = [m.user_id for m in db.query(models.RoomMember).filter(models.RoomMember.room_id == room.id)]
        hour = to_local(game.starts_at).strftime("%H:%M")
        place = f" en {game.place}" if game.place else ""
        notify(db, [{"user_id": uid, "type": "reminder", "url": f"/rooms/{room.id}", "tag": f"reminder-{room.id}",
                     "title": "⏰ Hoy toca bolos", "body": f"{room.name} · a las {hour}{place}. ¡Nos vemos en la bolera!"}
                    for uid in members])
        sent += 1
    db.commit()
    return sent


def run_scheduled(db: Session, now: dt.datetime = None):
    now = now or dt.datetime.utcnow()
    try:
        announce_nights(db, now)
        send_game_reminders(db, now)
        send_reminders(db, now)
    except Exception:
        logger.exception("Error en las tareas programadas de avisos")
        db.rollback()
