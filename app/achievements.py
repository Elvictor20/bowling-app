"""Logros de los jugadores.

Cada logro tiene uno o tres niveles (bronce, plata y oro). Se calculan a partir de todas las
partidas del jugador en cualquier sala; los conseguidos se guardan en user_achievements para
avisar de los nuevos y para calcular qué porcentaje de jugadores tiene cada uno.

Los marcados como «detallado» necesitan el marcador tirada a tirada (modo detallado).
"""
from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from . import models
from .timeutil import iso_utc, night_key, to_local


def game_value(score: int, strikes: int, spares: int) -> int:
    # Misma fórmula que el ranking (routers/rooms.py); está aquí para no crear importaciones circulares
    return score + 5 * spares + 10 * strikes


@dataclass(frozen=True)
class Achievement:
    id: str
    icon: str
    title: str
    description: str
    metric: str
    tiers: tuple            # ((objetivo, nombre del nivel o None), ...): 1 nivel o 3 (bronce, plata, oro)
    category: str
    secret: bool = False
    detailed: bool = False
    fun: bool = False


A = Achievement
ACHIEVEMENTS = [
    # Constancia
    A("first_game", "🎳", "Primera partida", "Juega tu primera partida", "games", ((1, None),), "constancia"),
    A("regular", "🗓️", "Jugador habitual", "Juega partidas", "games", ((10, "Habitual"), (50, "Veterano"), (100, "Centenario")), "constancia"),
    A("loyal", "📅", "Fiel a la bolera", "Juega semanas seguidas (al menos una noche por semana)", "week_streak", ((4, None), (8, None), (12, None)), "constancia"),
    A("marathon", "🏃", "Maratón", "Juega 5 partidas en una misma noche", "night_games", ((5, None),), "constancia"),
    A("night_owl", "🦉", "Noctámbulo", "Juega una partida después de las 23:00", "late_night", ((1, None),), "constancia"),
    A("anniversary", "🎂", "Aniversario", "Sigue jugando un año después de tu primera partida", "anniversary", ((1, None),), "constancia"),
    A("all_year", "🌍", "Todo el año", "Juega en 6 meses distintos", "months", ((6, None),), "constancia"),
    # Puntuación
    A("club_100", "🌱", "Club de los 100", "Haz 100 puntos o más en una partida", "best_score", ((100, None),), "puntuacion"),
    A("aim", "🎯", "Puntería", "Haz una partida de muchos puntos", "best_score", ((150, "Buena tarde"), (200, "Club de los 200"), (250, "Nivel pro")), "puntuacion"),
    A("perfect", "👑", "Partida perfecta", "Haz 300 puntos", "best_score", ((300, None),), "puntuacion"),
    A("personal_best", "📈", "Superación", "Bate tu mejor partida (a partir de tu 5.ª partida)", "personal_best", ((1, None),), "puntuacion"),
    A("hot_streak", "🔥", "En racha", "Haz 5 partidas seguidas por encima de tu media", "above_avg_run", ((5, None),), "puntuacion"),
    A("swiss_watch", "⌚", "Reloj suizo", "Haz 3 partidas seguidas con menos de 10 puntos de diferencia", "swiss", ((1, None),), "puntuacion"),
    A("carbon_copy", "🪞", "Calcado", "Haz dos partidas seguidas con la misma puntuación", "carbon_copy", ((1, None),), "puntuacion"),
    A("month_boost", "🚀", "Mejora del mes", "Sube tu media 15 puntos de un mes al siguiente", "month_boost", ((15, None),), "puntuacion"),
    # Plenos y semiplenos
    A("strike_rain", "⚡", "Lluvia de plenos", "Haz muchos plenos en una partida", "strikes_game", ((5, "Lluvia de plenos"), (7, "Tormenta"), (10, "Doble dígito")), "plenos"),
    A("sweeper", "🧹", "Barrendero", "Haz 5 semiplenos en una partida", "spares_game", ((5, None),), "plenos"),
    A("centurion", "💪", "Centurión", "Suma plenos entre todas tus partidas", "strikes_total", ((25, None), (100, "Centurión"), (250, None)), "plenos"),
    A("spare_collector", "🔲", "Coleccionista de semiplenos", "Suma semiplenos entre todas tus partidas", "spares_total", ((25, None), (100, None), (250, None)), "plenos"),
    A("craftsman", "🛠️", "Artesano", "Haz 150 puntos o más sin ningún pleno", "craftsman", ((1, None),), "plenos"),
    A("balanced", "⚖️", "Equilibrado", "Haz los mismos plenos que semiplenos en una partida (3 o más de cada)", "balanced", ((1, None),), "plenos"),
    # Tirada a tirada
    A("strike_chain", "🦃", "Cadena de plenos", "Haz plenos seguidos", "strike_run", ((3, "Turkey"), (4, "Hambone"), (6, "Six-pack")), "detallado", detailed=True),
    A("clean_game", "✨", "Partida limpia", "Ningún frame sin pleno o semipleno", "clean", ((1, None),), "detallado", detailed=True),
    A("golden_finish", "🏁", "Cierre de oro", "Haz 3 plenos en el frame 10", "golden_finish", ((1, None),), "detallado", detailed=True),
    A("strong_start", "🚦", "Arranque fuerte", "Haz pleno en los 3 primeros frames", "strong_start", ((1, None),), "detallado", detailed=True),
    A("no_gutter", "🧼", "Sin canal", "Haz una partida sin ninguna bola a cero", "no_gutter", ((1, None),), "detallado", detailed=True),
    A("heroic", "🦸", "Heroico", "Haz semipleno después de una primera bola a cero", "heroic", ((1, None),), "detallado", detailed=True),
    A("gutter_baptism", "🕳️", "Bautismo del canal", "Tira tu primera bola al canal", "gutter", ((1, None),), "detallado", detailed=True, fun=True),
    # Competición
    A("winner", "🏆", "Ganador", "Gana partidas contra al menos otro jugador", "wins", ((1, "Primera victoria"), (10, "Ganador nato"), (25, "Leyenda")), "competicion"),
    A("win_streak", "🔗", "Racha ganadora", "Gana partidas seguidas", "win_streak", ((3, "Imparable"), (5, "Dinastía"), (7, "Invencible")), "competicion"),
    A("night_king", "🌙", "Rey de la noche", "Gana noches de bolos (mejor puntuación media de la noche)", "nights_won", ((1, "Rey de la noche"), (5, "Emperador"), (10, "Leyenda de la bolera")), "competicion"),
    A("blowout", "💥", "Paliza", "Gana una partida por 50 puntos o más", "blowout", ((1, None),), "competicion"),
    A("photo_finish", "😅", "Por los pelos", "Gana una partida por 3 puntos o menos", "photo_finish", ((1, None),), "competicion"),
    A("giant_killer", "🗡️", "Matagigantes", "Gana una partida en la que juega el líder del top de la sala", "giant_killer", ((1, None),), "competicion"),
    A("comeback", "🔄", "Remontada", "Gana justo después de haber quedado último", "comeback", ((1, None),), "competicion"),
    A("beat_them_all", "🛡️", "Invicto ante todos", "Gana al menos una partida a cada jugador de una sala (mínimo 2 rivales)", "beat_all", ((1, None),), "competicion"),
    A("red_lantern", "🏮", "Farolillo rojo", "Queda último en 5 partidas", "last_places", ((5, None),), "competicion", fun=True),
    # Social
    A("nicknamed", "🏷️", "Bautizado", "Consigue motes", "nicknames", ((1, "Bautizado"), (3, "Famoso"), (5, "Mil caras")), "social"),
    A("globetrotter", "🧳", "Trotamundos", "Juega en 2 salas distintas", "rooms_played", ((2, None),), "social"),
    A("scorekeeper", "📝", "Apuntador oficial", "Registra partidas", "recorded", ((10, None), (25, None), (50, None)), "social"),
    A("host", "🏠", "Anfitrión", "Crea una sala en la que lleguen a jugar 4 personas", "host_players", ((4, None),), "social"),
    A("crowd", "👥", "Partida multitudinaria", "Juega una partida con 6 o más jugadores", "players_in_game", ((6, None),), "social"),
    # Secretos
    A("friday_13", "🔪", "Viernes 13", "Juega un viernes 13", "friday13", ((1, None),), "secretos", secret=True),
    A("epic_flop", "🥔", "Torta épica", "Haz menos de 50 puntos en una partida", "epic_flop", ((1, None),), "secretos", secret=True, fun=True),
    A("early_bird", "☀️", "Madrugador", "Juega una partida antes de las 17:00", "early", ((1, None),), "secretos", secret=True),
]
BY_ID = {a.id: a for a in ACHIEVEMENTS}
LEVEL_NAMES = {1: "Bronce", 2: "Plata", 3: "Oro"}


class Timeline:
    """Guarda cuándo alcanzó cada métrica cada valor máximo, para saber la fecha de cada logro."""

    def __init__(self):
        self.best = defaultdict(int)
        self.steps = defaultdict(list)

    def record(self, key, value, when):
        if value > self.best[key]:
            self.best[key] = value
            self.steps[key].append((value, when))

    def reached(self, key, goal):
        for value, when in self.steps[key]:
            if value >= goal:
                return when
        return None


# ---------- tirada a tirada ----------
def _rolls(frames):
    return [(f.get(k) or "").upper() for f in frames or [] for k in ("roll1", "roll2", "roll3") if (f.get(k) or "")]


def _complete(frames):
    return bool(frames) and len(frames) >= 10 and bool((frames[9].get("roll1") or "")) and bool((frames[9].get("roll2") or ""))


def max_strike_run(frames):
    run = best = 0
    for r in _rolls(frames):
        run = run + 1 if r == "X" else 0
        best = max(best, run)
    return best


def is_clean_game(frames):
    return _complete(frames) and all(
        (f.get("roll1") or "").upper() == "X" or (f.get("roll2") or "").upper() == "/" for f in frames[:10])


def frame_detail_metrics(frames):
    if not frames:
        return {}
    rolls = _rolls(frames)
    zero = {"-", "0"}
    tenth = [(frames[9].get(k) or "").upper() for k in ("roll1", "roll2", "roll3")] if len(frames) >= 10 else []
    return {
        "strike_run": max_strike_run(frames),
        "clean": int(is_clean_game(frames)),
        "golden_finish": int(tenth == ["X", "X", "X"]),
        "strong_start": int(len(frames) >= 3 and all((f.get("roll1") or "").upper() == "X" for f in frames[:3])),
        "no_gutter": int(_complete(frames) and not any(r in zero for r in rolls)),
        "heroic": int(any((f.get("roll1") or "") in zero and (f.get("roll2") or "") == "/" for f in frames)),
        "gutter": int(any(r in zero for r in rolls)),
    }


# ---------- cálculo ----------
def compute_timeline(user_id: int, db: Session) -> Timeline:
    tl = Timeline()
    my_scores = (
        db.query(models.GameScore)
        .join(models.Game, models.Game.id == models.GameScore.game_id)
        .filter(models.GameScore.user_id == user_id)
        .options(selectinload(models.GameScore.game).selectinload(models.Game.scores))
        .order_by(models.Game.played_at, models.Game.id)
        .all()
    )
    room_ids = {s.game.room_id for s in my_scores}
    room_games = defaultdict(list)
    if room_ids:
        for g in (db.query(models.Game).filter(models.Game.room_id.in_(room_ids))
                  .options(selectinload(models.Game.scores)).order_by(models.Game.played_at, models.Game.id)):
            room_games[g.room_id].append(g)

    games = wins = win_run = above_run = last_places = 0
    totals = {"strikes": 0, "spares": 0}
    scores_so_far = []
    first_at = None
    months, rooms = set(), set()
    month_scores = defaultdict(list)
    month_order = []
    night_count = defaultdict(int)
    last_week = None
    week_run = 0
    prev_multi_last = False
    beaten = defaultdict(set)

    for sc in my_scores:
        g, when = sc.game, sc.game.played_at
        local = to_local(when)
        games += 1
        tl.record("games", games, when)
        first_at = first_at or when
        rooms.add(g.room_id)
        tl.record("rooms_played", len(rooms), when)
        tl.record("players_in_game", len(g.scores), when)

        # Puntuación
        prev_best = max(scores_so_far) if scores_so_far else None
        if games >= 5 and sc.score > prev_best:
            tl.record("personal_best", 1, when)
        if scores_so_far and sc.score > sum(scores_so_far) / len(scores_so_far):
            above_run += 1
        else:
            above_run = 0
        tl.record("above_avg_run", above_run, when)
        if scores_so_far and sc.score == scores_so_far[-1]:
            tl.record("carbon_copy", 1, when)
        scores_so_far.append(sc.score)
        if len(scores_so_far) >= 3 and max(scores_so_far[-3:]) - min(scores_so_far[-3:]) < 10:
            tl.record("swiss", 1, when)
        tl.record("best_score", sc.score, when)
        if sc.score < 50:
            tl.record("epic_flop", 1, when)

        # Mejora de un mes al siguiente (meses en los que ha jugado)
        mkey = (local.year, local.month)
        if mkey not in month_scores:
            month_order.append(mkey)
        month_scores[mkey].append(sc.score)
        if len(month_order) >= 2 and month_order[-1] == mkey:
            prev = month_scores[month_order[-2]]
            cur = month_scores[mkey]
            tl.record("month_boost", sum(cur) / len(cur) - sum(prev) / len(prev), when)
        months.add(mkey)
        tl.record("months", len(months), when)

        # Plenos y semiplenos
        totals["strikes"] += sc.strikes
        totals["spares"] += sc.spares
        tl.record("strikes_game", sc.strikes, when)
        tl.record("spares_game", sc.spares, when)
        tl.record("strikes_total", totals["strikes"], when)
        tl.record("spares_total", totals["spares"], when)
        if sc.score >= 150 and sc.strikes == 0:
            tl.record("craftsman", 1, when)
        if sc.strikes == sc.spares >= 3:
            tl.record("balanced", 1, when)
        for key, val in frame_detail_metrics(sc.frames_data).items():
            tl.record(key, val, when)

        # Horarios (hora local de la bolera)
        if local.hour >= 23 or local.hour < 6:
            tl.record("late_night", 1, when)
        if 6 <= local.hour < 17:
            tl.record("early", 1, when)
        if local.weekday() == 4 and local.day == 13:
            tl.record("friday13", 1, when)
        if (when - first_at).days >= 365:
            tl.record("anniversary", 1, when)
        nk = night_key(when)
        night_count[nk] += 1
        tl.record("night_games", night_count[nk], when)
        monday = nk.toordinal() - nk.weekday()
        if last_week is None or monday - last_week > 7:
            week_run = 1
        elif monday - last_week == 7:
            week_run += 1
        last_week = monday
        tl.record("week_streak", week_run, when)

        # Competición
        if len(g.scores) >= 2:
            values = {s.user_id: game_value(s.score, s.strikes, s.spares) for s in g.scores}
            mine = values[user_id]
            best_other = max(v for uid, v in values.items() if uid != user_id)
            won = mine >= best_other
            if won:
                wins += 1
                win_run += 1
                tl.record("wins", wins, when)
                margin = mine - best_other
                if margin >= 50:
                    tl.record("blowout", 1, when)
                if 1 <= margin <= 3:
                    tl.record("photo_finish", 1, when)
                if prev_multi_last:
                    tl.record("comeback", 1, when)
                leader = room_leader_before(room_games[g.room_id], g)
                if leader is not None and leader != user_id and leader in values:
                    tl.record("giant_killer", 1, when)
            else:
                win_run = 0
            tl.record("win_streak", win_run, when)
            is_last = not won and mine == min(values.values())
            if is_last:
                last_places += 1
                tl.record("last_places", last_places, when)
            prev_multi_last = is_last
            # Invicto ante todos: rivales de la sala a los que ya ha ganado alguna vez
            for uid, v in values.items():
                if uid != user_id and mine > v:
                    beaten[g.room_id].add(uid)
            rivals = {s.user_id for rg in room_games[g.room_id] if rg.played_at <= when for s in rg.scores} - {user_id}
            if len(rivals) >= 2 and rivals <= beaten[g.room_id]:
                tl.record("beat_all", 1, when)

    # Noches ganadas (por sala)
    nights_won = []
    for rid, gs in room_games.items():
        nights = defaultdict(list)
        for g in gs:
            nights[night_key(g.played_at)].append(g)
        for ng in nights.values():
            acc = defaultdict(list)
            for g in ng:
                for s in g.scores:
                    acc[s.user_id].append(game_value(s.score, s.strikes, s.spares))
            if user_id in acc and len(acc) >= 2:
                avgs = {uid: sum(v) / len(v) for uid, v in acc.items()}
                if avgs[user_id] == max(avgs.values()):
                    nights_won.append(max(g.played_at for g in ng))
    for i, when in enumerate(sorted(nights_won), start=1):
        tl.record("nights_won", i, when)

    # Motes, partidas apuntadas y salas creadas
    nicks = (db.query(models.UserNickname).filter(models.UserNickname.user_id == user_id)
             .order_by(models.UserNickname.created_at, models.UserNickname.id).all())
    for i, n in enumerate(nicks, start=1):
        tl.record("nicknames", i, n.created_at)
    recorded = (db.query(models.Game).filter(models.Game.recorded_by == user_id)
                .order_by(models.Game.played_at, models.Game.id).all())
    for i, g in enumerate(recorded, start=1):
        tl.record("recorded", i, g.played_at)
    for room in db.query(models.Room).filter(models.Room.created_by == user_id).all():
        seen = set()
        for g in (db.query(models.Game).filter(models.Game.room_id == room.id)
                  .options(selectinload(models.Game.scores)).order_by(models.Game.played_at, models.Game.id)):
            seen |= {s.user_id for s in g.scores}
            tl.record("host_players", len(seen), g.played_at)
    return tl


def room_leader_before(games, game):
    """Líder del top de Puntuación de la sala justo antes de esta partida (None si no había partidas)."""
    acc = defaultdict(list)
    for g in games:
        if (g.played_at, g.id) >= (game.played_at, game.id):
            break
        for s in g.scores:
            acc[s.user_id].append(game_value(s.score, s.strikes, s.spares))
    if not acc:
        return None
    return max(acc, key=lambda uid: sum(acc[uid]) / len(acc[uid]))


def levels_for(tl: Timeline):
    """{id de logro: [(nivel, fecha), ...]} con los niveles alcanzados."""
    out = {}
    for a in ACHIEVEMENTS:
        reached = []
        for level, (goal, _) in enumerate(a.tiers, start=1):
            when = tl.reached(a.metric, goal)
            if when is None:
                break
            reached.append((level, when))
        out[a.id] = reached
    return out


# ---------- persistencia, avisos y rareza ----------
def sync_achievements(user_id: int, db: Session, notified: bool = False) -> list:
    """Guarda los niveles nuevos y devuelve los que no estaban guardados."""
    have = {(r.achievement_id, r.level) for r in db.query(models.UserAchievement).filter(models.UserAchievement.user_id == user_id)}
    new = []
    for aid, reached in levels_for(compute_timeline(user_id, db)).items():
        for level, when in reached:
            if (aid, level) not in have:
                row = models.UserAchievement(user_id=user_id, achievement_id=aid, level=level, unlocked_at=when, notified=notified)
                db.add(row)
                new.append(row)
    db.commit()
    return new


def backfill_achievements(db: Session) -> int:
    """Al estrenar la tabla, guarda los logros ya conseguidos sin avisar (no es que se acaben de ganar)."""
    if db.query(models.UserAchievement).first() is not None:
        return 0
    user_ids = [uid for (uid,) in db.query(models.GameScore.user_id).distinct()]
    for uid in user_ids:
        sync_achievements(uid, db, notified=True)
    return len(user_ids)


def rarity_table(db: Session):
    players = db.query(func.count(func.distinct(models.GameScore.user_id))).scalar() or 0
    counts = defaultdict(int)
    for aid, level, n in (db.query(models.UserAchievement.achievement_id, models.UserAchievement.level, func.count())
                          .group_by(models.UserAchievement.achievement_id, models.UserAchievement.level)):
        counts[(aid, level)] = n
    return players, counts


def notice(row: models.UserAchievement, user: models.User = None) -> dict:
    a = BY_ID[row.achievement_id]
    tier_name = a.tiers[row.level - 1][1]
    return {
        "user_id": row.user_id, "full_name": user.full_name if user else None, "username": user.username if user else None,
        "id": a.id, "icon": a.icon, "title": tier_name or a.title,
        "level": row.level, "max_level": len(a.tiers),
        "level_name": LEVEL_NAMES[row.level] if len(a.tiers) > 1 else None,
    }


def achievements_payload(user_id: int, db: Session) -> list:
    tl = compute_timeline(user_id, db)
    levels = levels_for(tl)
    players, counts = rarity_table(db)
    discovered = {aid for (aid, _), n in counts.items() if n}
    pct = lambda aid, level: round(counts[(aid, level)] / players * 100, 1) if players else 0.0
    out = []
    for a in ACHIEVEMENTS:
        reached = levels[a.id]
        level = len(reached)
        max_level = len(a.tiers)
        hidden = a.secret and level == 0 and a.id not in discovered
        next_goal = a.tiers[level][0] if level < max_level else a.tiers[-1][0]
        best = tl.best[a.metric]  # progreso hacia el siguiente nivel
        out.append({
            "id": a.id, "category": a.category,
            "icon": "❓" if hidden else a.icon,
            "title": "Logro oculto" if hidden else a.title,
            "description": "Sigue jugando para descubrirlo" if hidden else a.description,
            "secret": a.secret, "hidden": hidden, "detailed": a.detailed, "fun": a.fun,
            "level": level, "max_level": max_level,
            "level_name": (a.tiers[level - 1][1] or LEVEL_NAMES[level]) if level and max_level > 1 else None,
            "unlocked": level > 0,
            "unlocked_at": iso_utc(reached[-1][1]) if reached else None,
            "progress": 0 if hidden else int(max(0, min(best, next_goal))),
            "goal": next_goal,
            "rarity": pct(a.id, level or 1),
            "tiers": [] if hidden else [
                {"level": i, "goal": goal, "name": name or (LEVEL_NAMES[i] if max_level > 1 else None),
                 "unlocked_at": iso_utc(reached[i - 1][1]) if i <= level else None, "rarity": pct(a.id, i)}
                for i, (goal, name) in enumerate(a.tiers, start=1)
            ],
        })
    return out
