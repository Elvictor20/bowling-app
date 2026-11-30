import datetime
import enum
from sqlalchemy import Boolean, Column, Date, Integer, String, ForeignKey, DateTime, Enum, UniqueConstraint, JSON
from sqlalchemy.orm import relationship
from .database import Base

class RoleEnum(str, enum.Enum):
    OWNER = "OWNER"
    EDITOR = "EDITOR"
    VIEWER = "VIEWER"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    phone_number = Column(String)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    reset_token = Column(String, index=True, nullable=True)
    reset_token_expires_at = Column(DateTime, nullable=True)

    nicknames = relationship("UserNickname", back_populates="user", cascade="all, delete-orphan")
    rooms_created = relationship("Room", back_populates="creator")
    room_memberships = relationship("RoomMember", back_populates="user", cascade="all, delete-orphan")
    games_recorded = relationship("Game", back_populates="recorder")
    scores = relationship("GameScore", back_populates="user", cascade="all, delete-orphan")

class UserNickname(Base):
    __tablename__ = "user_nicknames"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    nickname = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    user = relationship("User", back_populates="nicknames")

class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    creator = relationship("User", back_populates="rooms_created")
    members = relationship("RoomMember", back_populates="room", cascade="all, delete-orphan")
    games = relationship("Game", back_populates="room", cascade="all, delete-orphan")

class RoomMember(Base):
    __tablename__ = "room_members"

    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role = Column(Enum(RoleEnum), default=RoleEnum.VIEWER, nullable=False)

    room = relationship("Room", back_populates="members")
    user = relationship("User", back_populates="room_memberships")

    __table_args__ = (UniqueConstraint('room_id', 'user_id', name='_room_user_uc'),)

class Game(Base):
    __tablename__ = "games"

    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False)
    recorded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    played_at = Column(DateTime, default=datetime.datetime.utcnow)

    room = relationship("Room", back_populates="games")
    recorder = relationship("User", back_populates="games_recorded")
    scores = relationship("GameScore", back_populates="game", cascade="all, delete-orphan")

class GameScore(Base):
    __tablename__ = "game_scores"

    id = Column(Integer, primary_key=True, index=True)
    game_id = Column(Integer, ForeignKey("games.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    score = Column(Integer, nullable=False)
    strikes = Column(Integer, default=0)
    spares = Column(Integer, default=0)
    frames_data = Column(JSON, nullable=True)

    game = relationship("Game", back_populates="scores")
    user = relationship("User", back_populates="scores")


class UserAchievement(Base):
    """Logros (y niveles) que ya ha conseguido cada usuario: sirve para avisar de los nuevos y calcular la rareza."""
    __tablename__ = "user_achievements"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    achievement_id = Column(String, nullable=False)
    level = Column(Integer, nullable=False, default=1)
    unlocked_at = Column(DateTime, nullable=False)
    notified = Column(Boolean, nullable=False, default=False)  # ya se le ha mostrado el aviso

    __table_args__ = (UniqueConstraint("user_id", "achievement_id", "level", name="_user_achievement_level_uc"),)


class PushSubscription(Base):
    """Un navegador o móvil suscrito a las notificaciones push de un usuario."""
    __tablename__ = "push_subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    endpoint = Column(String, nullable=False, unique=True)
    p256dh = Column(String, nullable=False)
    auth = Column(String, nullable=False)
    user_agent = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class NotificationSettings(Base):
    """Qué tipos de aviso quiere recibir cada usuario ({tipo: true/false}; lo que falta, activado)."""
    __tablename__ = "notification_settings"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    settings = Column(JSON, nullable=False, default=dict)


class RoomSettings(Base):
    """Día y hora fijos de bolos de una sala, para el recordatorio."""
    __tablename__ = "room_settings"

    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True)
    weekday = Column(Integer, nullable=True)          # 0 = lunes … 6 = domingo
    time = Column(String, nullable=True)              # «HH:MM», hora local de la quedada
    last_reminder_date = Column(Date, nullable=True)


class UserPreference(Base):
    """Preferencias de cada usuario que no son datos de su perfil (de momento, el estilo de la web)."""
    __tablename__ = "user_preferences"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    theme = Column(String, nullable=True)


class ScheduledGame(Base):
    """Próxima partida de una sala: día, hora y sitio que fija un editor o el propietario."""
    __tablename__ = "scheduled_games"

    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True)  # una por sala
    starts_at = Column(DateTime, nullable=False)       # UTC
    place = Column(String, nullable=True)
    note = Column(String, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    reminder_sent = Column(Boolean, nullable=False, default=False)


class Duel(Base):
    """Duelo de billar entre dos equipos (uno contra uno o por parejas)."""
    __tablename__ = "duels"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    players = relationship("DuelPlayer", cascade="all, delete-orphan", order_by="DuelPlayer.id")
    games = relationship("DuelGame", cascade="all, delete-orphan")


class DuelPlayer(Base):
    __tablename__ = "duel_players"

    id = Column(Integer, primary_key=True)
    duel_id = Column(Integer, ForeignKey("duels.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    team = Column(String(1), nullable=False)          # «A» o «B»

    user = relationship("User")
    __table_args__ = (UniqueConstraint("duel_id", "user_id", name="_duel_player_uc"),)


class DuelGame(Base):
    """Una partida de billar de un duelo."""
    __tablename__ = "duel_games"

    id = Column(Integer, primary_key=True)
    duel_id = Column(Integer, ForeignKey("duels.id", ondelete="CASCADE"), nullable=False, index=True)
    result = Column(String(4), nullable=False)        # «A», «B» o «DRAW»
    reason = Column(String(5), nullable=True)         # «ALL» (metió todas) o «BLACK» (el otro metió la negra)
    played_at = Column(DateTime, nullable=False)      # UTC
    recorded_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)


class NightAnnouncement(Base):
    """Noches de bolos cuyo ganador ya se ha anunciado."""
    __tablename__ = "night_announcements"

    id = Column(Integer, primary_key=True)
    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False)
    night_date = Column(Date, nullable=False)

    __table_args__ = (UniqueConstraint("room_id", "night_date", name="_room_night_uc"),)
