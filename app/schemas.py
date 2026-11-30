import re
from pydantic import BaseModel, Field, EmailStr, model_validator, field_validator
from typing import Annotated, List, Optional, Any
from pydantic import PlainSerializer
from datetime import datetime
from .models import RoleEnum
from .timeutil import iso_utc

# La base de datos guarda UTC sin zona; la API lo devuelve como «...Z»
UTCDateTime = Annotated[datetime, PlainSerializer(iso_utc, return_type=str)]

# Users
def check_password(v: str) -> str:
    if not 8 <= len(v) <= 128:
        raise ValueError("La contraseña debe tener entre 8 y 128 caracteres")
    return v

USERNAME_RE = re.compile(r"[A-Za-z0-9_.-]{3,30}")
USERNAME_RULE = "El usuario debe tener entre 3 y 30 caracteres: letras, números, punto, guion o guion bajo"


def check_username(v):
    if v is not None and not USERNAME_RE.fullmatch(v):
        raise ValueError(USERNAME_RULE)
    return v


def check_full_name(v):
    if v is not None and not 1 <= len(v) <= 60:
        raise ValueError("El nombre debe tener entre 1 y 60 caracteres")
    return v


def strip_text(v):
    return v.strip() if isinstance(v, str) else v


class UserCreate(BaseModel):
    email: EmailStr
    username: str
    password: str
    full_name: str
    phone_number: Optional[str] = None

    _strip = field_validator("username", "full_name", "phone_number", mode="before")(strip_text)
    _password = field_validator("password")(check_password)
    _username = field_validator("username")(check_username)
    _full_name = field_validator("full_name")(check_full_name)

class UserResponse(BaseModel):
    id: int
    email: str
    username: str
    full_name: str
    phone_number: Optional[str] = None
    created_at: UTCDateTime

    class Config:
        from_attributes = True

class UserBrief(BaseModel):
    """Otro jugador dentro de una sala o una partida: sin correo ni teléfono."""
    id: int
    username: str
    full_name: str

    class Config:
        from_attributes = True


class PublicUser(BaseModel):
    """Lo que cualquiera puede ver de otro jugador: nunca el correo ni el teléfono."""
    id: int
    username: str
    full_name: str
    created_at: UTCDateTime
    total_score: int
    total_strikes: int
    total_spares: int
    games_played: int
    nicknames: List[str]


class UserStats(UserResponse):
    total_score: int
    total_strikes: int
    total_spares: int
    nicknames: List[str]

class UserUpdate(BaseModel):
    """Campos editables del perfil; los que no se envían no cambian."""
    full_name: Optional[str] = None
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = None
    current_password: Optional[str] = None  # obligatoria solo para cambiar el correo

    _strip = field_validator("full_name", "username", "phone_number", mode="before")(strip_text)
    _username = field_validator("username")(check_username)
    _full_name = field_validator("full_name")(check_full_name)

class UserUpdateResponse(UserResponse):
    access_token: str  # el token va ligado al usuario, así que se renueva al guardar

class AchievementTier(BaseModel):
    level: int
    goal: int
    name: Optional[str] = None
    unlocked_at: Optional[str] = None
    rarity: float

class Achievement(BaseModel):
    id: str
    category: str
    icon: str
    title: str
    description: str
    secret: bool
    hidden: bool          # secreto que aún no ha conseguido nadie
    detailed: bool        # solo con partidas en modo detallado
    fun: bool
    level: int            # 0 = sin conseguir; 1-3 = bronce, plata, oro
    max_level: int
    level_name: Optional[str] = None
    unlocked: bool
    unlocked_at: Optional[str] = None
    progress: int
    goal: int
    rarity: float         # % de jugadores con este logro (o con su nivel actual)
    tiers: List[AchievementTier]

class AchievementOwner(BaseModel):
    id: int
    full_name: str
    username: str

class AchievementsPage(BaseModel):
    user: AchievementOwner
    unlocked: int
    total: int
    achievements: List[Achievement]

class AchievementNotice(BaseModel):
    user_id: int
    full_name: Optional[str] = None
    username: Optional[str] = None
    id: str
    icon: str
    title: str
    level: int
    max_level: int
    level_name: Optional[str] = None

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

    _password = field_validator("new_password")(check_password)

# Rooms
class RoomCreate(BaseModel):
    name: str

class RoomResponse(BaseModel):
    id: int
    name: str
    created_by: int
    created_at: UTCDateTime

    class Config:
        from_attributes = True

class RoomMemberCreate(BaseModel):
    username: str

class RoomMemberUpdate(BaseModel):
    role: RoleEnum

class RoomMemberResponse(BaseModel):
    id: int
    room_id: int
    user_id: int
    role: RoleEnum
    user: UserBrief

    class Config:
        from_attributes = True

# Games
class GameScoreCreate(BaseModel):
    user_id: int
    score: int = Field(ge=0, le=300)
    strikes: int = Field(ge=0, le=12, default=0)
    spares: int = Field(ge=0, le=10, default=0)
    nickname: Optional[str] = None
    frames_data: Optional[Any] = None

    @model_validator(mode="after")
    def check_strikes_and_spares(self):
        # Una partida tiene como mucho 12 plenos/semiplenos en total (9 frames + 3 tiradas del 10.º)
        # y cada pleno o semipleno vale al menos 10 puntos.
        marks = self.strikes + self.spares
        if marks > 12:
            raise ValueError("Una partida no puede tener más de 12 plenos y semiplenos en total")
        if self.score < 10 * marks:
            raise ValueError(f"Con {self.strikes} plenos y {self.spares} semiplenos la puntuación mínima es {10 * marks}")
        return self

class GameCreate(BaseModel):
    scores: List[GameScoreCreate]

class GameScoreResponse(BaseModel):
    id: int
    user_id: int
    score: int
    strikes: int
    spares: int
    frames_data: Optional[Any] = None
    user: Optional[UserBrief] = None

    class Config:
        from_attributes = True

class GameResponse(BaseModel):
    id: int
    room_id: int
    recorded_by: int
    played_at: UTCDateTime
    scores: List[GameScoreResponse]
    new_achievements: List["AchievementNotice"] = []  # solo al guardar una partida

    class Config:
        from_attributes = True

# Leaderboard
class LeaderboardEntry(BaseModel):
    rank: Optional[int] = None  # None si aún no ha jugado ninguna partida
    user_id: int
    full_name: str
    username: str
    games_played: int
    average: float
    total_score: int
    total_strikes: int
    total_spares: int
    wins: int
    nickname: Optional[str] = None   # el último mote que le han puesto

class PlayerStatEntry(BaseModel):
    user_id: int
    username: str
    scores: List[Optional[int]]
    details: List[Optional[dict]]

class RoomRecord(BaseModel):
    highest_score: Optional[dict] = None
    strike_king: Optional[dict] = None
    most_fit: Optional[dict] = None

class RoomStatsResponse(BaseModel):
    labels: List[str]
    players: List[PlayerStatEntry]
    records: RoomRecord

# Auth
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class ReminderSettings(BaseModel):
    weekday: Optional[int] = Field(default=None, ge=0, le=6)   # 0 = lunes … 6 = domingo
    time: Optional[str] = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class ScheduledGameIn(BaseModel):
    starts_at: datetime        # con zona horaria (la del móvil); sin zona se entiende hora de la bolera
    place: Optional[str] = Field(default=None, max_length=80)
    note: Optional[str] = Field(default=None, max_length=200)

    @field_validator("place", "note")
    @classmethod
    def strip_text(cls, v):
        v = (v or "").strip()
        return v or None

class ScheduledGameOut(BaseModel):
    starts_at: UTCDateTime
    place: Optional[str] = None
    note: Optional[str] = None
    created_by: Optional[str] = None     # usuario de quien la fijó
    updated_at: UTCDateTime


class ThemeChoice(BaseModel):
    theme: str

    @field_validator("theme")
    @classmethod
    def known_theme(cls, v):
        from .themes import valid
        if not valid(v):
            raise ValueError("Ese estilo no existe")
        return v


# Billar
class DuelCreate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=40)
    team_a: List[int] = Field(min_length=1, max_length=4)
    team_b: List[int] = Field(min_length=1, max_length=4)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v):
        v = (v or "").strip()
        return v or None

    @model_validator(mode="after")
    def different_players(self):
        if len(set(self.team_a)) != len(self.team_a) or len(set(self.team_b)) != len(self.team_b):
            raise ValueError("Hay un jugador repetido")
        if set(self.team_a) & set(self.team_b):
            raise ValueError("Un jugador no puede estar en los dos equipos")
        return self

class DuelGameCreate(BaseModel):
    result: str = Field(pattern=r"^(A|B|DRAW)$")
    reason: Optional[str] = Field(default=None, pattern=r"^(ALL|BLACK)$")
    played_at: datetime      # con zona horaria (la del móvil); sin zona se entiende hora de la bolera

    @model_validator(mode="after")
    def reason_matches_result(self):
        if self.result == "DRAW":
            self.reason = None
        elif not self.reason:
            raise ValueError("Falta cómo se ha ganado: metiendo todas o porque el otro metió la negra")
        return self

class DuelUser(BaseModel):
    id: int
    username: str
    full_name: str

class DuelGameOut(BaseModel):
    id: int
    result: str
    reason: Optional[str] = None
    played_at: UTCDateTime
    recorded_by: Optional[str] = None

class DuelSummary(BaseModel):
    id: int
    name: Optional[str] = None
    team_a: List[DuelUser]
    team_b: List[DuelUser]
    wins_a: int
    wins_b: int
    draws: int
    games_played: int
    last_played_at: Optional[UTCDateTime] = None
    created_at: UTCDateTime

class DuelDetail(DuelSummary):
    games: List[DuelGameOut]
