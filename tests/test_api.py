import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import os
import sys

# Add app to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
# En los tests los correos se imprimen en la consola en vez de enviarse
os.environ.setdefault("EMAILS_CONSOLE", "true")
os.environ.setdefault("APP_URL", "https://bolos.example")

from app.main import app
from app.database import Base, get_db
from app import models, auth

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_bowling.db"

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture
def sent_resets(monkeypatch):
    """Guarda (correo, token) de cada enlace de recuperación que se envía."""
    sent = []
    from app.routers import auth as auth_router
    monkeypatch.setattr(auth_router, "send_reset_password_email", lambda email, name, token: sent.append((email, token)))
    return sent

@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    # No teardown needed as we drop before each

def test_register_and_login():
    # Register
    res = client.post("/api/auth/register", json={
        "email": "test@test.com",
        "username": "testuser",
        "password": "testpassword",
        "full_name": "Test User",
        "phone_number": "123456789"
    })
    assert res.status_code == 200
    assert res.json()["username"] == "testuser"

    # Login
    res2 = client.post("/api/auth/login", data={
        "username": "test@test.com",
        "password": "testpassword"
    })
    assert res2.status_code == 200
    assert "access_token" in res2.json()

def test_create_room_and_leaderboard():
    # Setup users
    client.post("/api/auth/register", json={"email": "user1@test.com", "username": "user1", "password": "secreto123", "full_name": "User 1"})
    client.post("/api/auth/register", json={"email": "user2@test.com", "username": "user2", "password": "secreto123", "full_name": "User 2"})

    token1 = client.post("/api/auth/login", data={"username": "user1@test.com", "password": "secreto123"}).json()["access_token"]
    
    # Create room
    headers = {"Authorization": f"Bearer {token1}"}
    res = client.post("/api/rooms", json={"name": "Test Room"}, headers=headers)
    assert res.status_code == 200
    room_id = res.json()["id"]

    # Add member
    res_add = client.post(f"/api/rooms/{room_id}/members", json={"username": "user2"}, headers=headers)
    assert res_add.status_code == 200

    # Add game
    game_payload = {
        "scores": [
            {"user_id": 1, "score": 200, "strikes": 5, "spares": 2, "nickname": "Pro"},
            {"user_id": 2, "score": 150, "strikes": 2, "spares": 4}
        ]
    }
    res_game = client.post(f"/api/rooms/{room_id}/games", json=game_payload, headers=headers)
    assert res_game.status_code == 200

    # Get Leaderboard
    res_lb = client.get(f"/api/rooms/{room_id}/leaderboard", headers=headers)
    assert res_lb.status_code == 200
    lb = res_lb.json()
    assert len(lb) == 2
    assert lb[0]["user_id"] == 1
    assert lb[0]["total_score"] == 200
    assert lb[1]["user_id"] == 2
    assert lb[1]["total_score"] == 150

    # Get User Profile to check nickname
    res_me = client.get("/api/users/me", headers=headers)
    assert res_me.status_code == 200
    assert "Pro" in res_me.json()["nicknames"]

def test_perfect_game_and_history():
    # Setup users
    client.post("/api/auth/register", json={"email": "pro@test.com", "username": "pro", "password": "secreto123", "full_name": "Pro Bowler"})
    token = client.post("/api/auth/login", data={"username": "pro@test.com", "password": "secreto123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    res_room = client.post("/api/rooms", json={"name": "Tournament Room"}, headers=headers)
    room_id = res_room.json()["id"]

    # Perfect Game
    frames_perfect = []
    for i in range(9):
        frames_perfect.append({"roll1": "X", "roll2": "", "roll3": "", "score": (i+1)*30})
    frames_perfect.append({"roll1": "X", "roll2": "X", "roll3": "X", "score": 300})
    
    game_payload_perfect = {
        "scores": [
            {
                "user_id": 1,
                "score": 300,
                "strikes": 12,
                "spares": 0,
                "frames_data": frames_perfect
            }
        ]
    }
    res_game1 = client.post(f"/api/rooms/{room_id}/games", json=game_payload_perfect, headers=headers)
    assert res_game1.status_code == 200

    # All Spares (5 and /) -> 150 points
    frames_spares = []
    running = 0
    for i in range(9):
        running += 15
        frames_spares.append({"roll1": "5", "roll2": "/", "roll3": "", "score": running})
    frames_spares.append({"roll1": "5", "roll2": "/", "roll3": "5", "score": 150})
    
    game_payload_spares = {
        "scores": [
            {
                "user_id": 1,
                "score": 150,
                "strikes": 0,
                "spares": 10,
                "frames_data": frames_spares
            }
        ]
    }
    res_game2 = client.post(f"/api/rooms/{room_id}/games", json=game_payload_spares, headers=headers)
    assert res_game2.status_code == 200

    # History Aggregation
    res_history = client.get(f"/api/rooms/{room_id}/games", headers=headers)
    assert res_history.status_code == 200
    games = res_history.json()
    assert len(games) == 2
    
    # We should calculate the aggregations over the scores (simulating frontend check)
    g1 = games[0] # The latest one is the all-spares
    g2 = games[1] # The perfect game
    
    # Assert perfectly stored frames
    assert g1["scores"][0]["frames_data"][-1]["score"] == 150
    assert g2["scores"][0]["frames_data"][-1]["score"] == 300
    
    # Check aggregation of Room Leaderboard
    res_lb = client.get(f"/api/rooms/{room_id}/leaderboard", headers=headers)
    lb = res_lb.json()
    assert lb[0]["total_score"] == 450
    assert lb[0]["total_strikes"] == 12
    assert lb[0]["total_spares"] == 10
    
    # Test Stats endpoint
    res_stats = client.get(f"/api/rooms/{room_id}/stats", headers=headers)
    assert res_stats.status_code == 200
    stats = res_stats.json()
    
    # Validate chronological order (game1 was perfect, game2 was spares)
    assert len(stats["labels"]) == 2
    
    player_stats = next(p for p in stats["players"] if p["user_id"] == 1)
    assert player_stats["scores"] == [300, 150]
    
    assert stats["records"]["highest_score"]["score"] == 300
    assert stats["records"]["strike_king"]["total_strikes"] == 12
    # «Más en forma» pide al menos 4 partidas
    assert stats["records"]["most_fit"] is None

def test_password_recovery_flow(sent_resets):
    # Setup user
    email = "recovery@test.com"
    client.post("/api/auth/register", json={"email": email, "username": "recovery_user", "password": "old_password", "full_name": "Recovery"})
    
    # 1. Forgot password - valid email
    res_forgot = client.post("/api/auth/forgot-password", json={"email": email})
    assert res_forgot.status_code == 200
    assert "recibirás un enlace" in res_forgot.json()["message"]
    
    # Se ha enviado un enlace, y en la base de datos solo está su hash
    assert len(sent_resets) == 1 and sent_resets[0][0] == email
    token = sent_resets[0][1]
    db_gen = TestingSessionLocal()
    try:
        user = db_gen.query(models.User).filter(models.User.email == email).first()
        assert user.reset_token is not None and user.reset_token != token
        assert user.reset_token_expires_at is not None
        
        # 2. Reset password - invalid token
        res_reset_invalid = client.post("/api/auth/reset-password", json={"token": "invalid_token", "new_password": "new_password"})
        assert res_reset_invalid.status_code == 400
        
        # 3. Reset password - valid token
        res_reset = client.post("/api/auth/reset-password", json={"token": token, "new_password": "new_password"})
        assert res_reset.status_code == 200
        
        # Ensure token is cleared
        db_gen.refresh(user)
        assert user.reset_token is None
    finally:
        db_gen.close()
    
    # 4. Old password should fail
    res_login_old = client.post("/api/auth/login", data={"username": email, "password": "old_password"})
    assert res_login_old.status_code == 401
    
    # 5. New password should work
    res_login_new = client.post("/api/auth/login", data={"username": email, "password": "new_password"})
    assert res_login_new.status_code == 200
    assert "access_token" in res_login_new.json()


def _setup_room_with_two_players():
    client.post("/api/auth/register", json={"email": "a@test.com", "username": "jugadora", "password": "secreto123", "full_name": "A"})
    client.post("/api/auth/register", json={"email": "b@test.com", "username": "jugadorb", "password": "secreto123", "full_name": "B"})
    token = client.post("/api/auth/login", data={"username": "a@test.com", "password": "secreto123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    room_id = client.post("/api/rooms", json={"name": "Media"}, headers=headers).json()["id"]
    client.post(f"/api/rooms/{room_id}/members", json={"username": "jugadorb"}, headers=headers)
    return room_id, headers


def _play(room_id, headers, scores):
    res = client.post(f"/api/rooms/{room_id}/games", json={"scores": scores}, headers=headers)
    assert res.status_code == 200, res.text


def test_leaderboard_ranks_by_average_not_by_games_played():
    room_id, headers = _setup_room_with_two_players()
    # A juega 2 partidas buenas, B juega 5 peores: B suma más puntos pero A tiene mejor media
    for _ in range(2):
        _play(room_id, headers, [{"user_id": 1, "score": 180, "strikes": 4, "spares": 3}])
    for _ in range(5):
        _play(room_id, headers, [{"user_id": 2, "score": 120, "strikes": 1, "spares": 2}])

    lb = client.get(f"/api/rooms/{room_id}/leaderboard", headers=headers).json()
    assert [e["user_id"] for e in lb] == [1, 2]
    assert lb[0]["total_score"] < lb[1]["total_score"]
    # (180 + 5*3 + 10*4) = 235 por partida; (120 + 5*2 + 10*1) = 140 por partida
    assert lb[0]["average"] == 235.0
    assert lb[1]["average"] == 140.0
    assert lb[0]["games_played"] == 2 and lb[1]["games_played"] == 5
    assert [e["rank"] for e in lb] == [1, 2]


def test_one_great_game_beats_many_average_games():
    room_id, headers = _setup_room_with_two_players()
    # Sin mínimo de partidas: cuenta la media, no cuántas se han jugado
    _play(room_id, headers, [{"user_id": 2, "score": 220, "strikes": 7, "spares": 2}])
    for _ in range(4):
        _play(room_id, headers, [{"user_id": 1, "score": 130, "strikes": 2, "spares": 2}])

    lb = client.get(f"/api/rooms/{room_id}/leaderboard", headers=headers).json()
    assert [(e["user_id"], e["rank"]) for e in lb] == [(2, 1), (1, 2)]


def test_player_without_games_goes_last_without_rank():
    room_id, headers = _setup_room_with_two_players()
    _play(room_id, headers, [{"user_id": 2, "score": 90, "strikes": 0, "spares": 1}])
    lb = client.get(f"/api/rooms/{room_id}/leaderboard", headers=headers).json()
    assert [(e["user_id"], e["rank"]) for e in lb] == [(2, 1), (1, None)]


def test_member_without_games_has_zero_average():
    room_id, headers = _setup_room_with_two_players()
    lb = client.get(f"/api/rooms/{room_id}/leaderboard", headers=headers).json()
    assert all(e["games_played"] == 0 and e["average"] == 0 and e["rank"] is None for e in lb)


@pytest.mark.parametrize("score", [
    {"user_id": 1, "score": 300, "strikes": 13, "spares": 0},   # más de 12 plenos
    {"user_id": 1, "score": 200, "strikes": 0, "spares": 11},   # más de 10 semiplenos
    {"user_id": 1, "score": 250, "strikes": 9, "spares": 4},    # más de 12 en total
    {"user_id": 1, "score": 50, "strikes": 6, "spares": 0},     # 6 plenos valen al menos 60
])
def test_impossible_strikes_and_spares_are_rejected(score):
    room_id, headers = _setup_room_with_two_players()
    res = client.post(f"/api/rooms/{room_id}/games", json={"scores": [score]}, headers=headers)
    assert res.status_code == 422


def _setup_room_with_three_players():
    room_id, headers = _setup_room_with_two_players()
    client.post("/api/auth/register", json={"email": "c@test.com", "username": "jugadorc", "password": "secreto123", "full_name": "C"})
    client.post(f"/api/rooms/{room_id}/members", json={"username": "jugadorc"}, headers=headers)
    return room_id, headers


def _top(room_id, headers, by):
    res = client.get(f"/api/rooms/{room_id}/leaderboard?by={by}", headers=headers)
    assert res.status_code == 200, res.text
    return [(e["user_id"], e["rank"]) for e in res.json()]


def test_strikes_and_spares_tops_rank_by_totals():
    room_id, headers = _setup_room_with_three_players()
    _play(room_id, headers, [{"user_id": 1, "score": 200, "strikes": 6, "spares": 1},
                             {"user_id": 2, "score": 150, "strikes": 2, "spares": 6},
                             {"user_id": 3, "score": 120, "strikes": 2, "spares": 3}])
    _play(room_id, headers, [{"user_id": 2, "score": 160, "strikes": 3, "spares": 5}])
    # Plenos: A 6, B 5, C 2
    assert _top(room_id, headers, "strikes") == [(1, 1), (2, 2), (3, 3)]
    # Semiplenos: B 11, C 3, A 1
    assert _top(room_id, headers, "spares") == [(2, 1), (3, 2), (1, 3)]


def test_wins_top_counts_won_games_with_ties_and_skips_solo_games():
    room_id, headers = _setup_room_with_three_players()
    # A gana; B y C empatan a valor 150 y ganan los dos; partida en solitario de C no cuenta
    _play(room_id, headers, [{"user_id": 1, "score": 190, "strikes": 3, "spares": 2},
                             {"user_id": 2, "score": 140, "strikes": 1, "spares": 0}])
    _play(room_id, headers, [{"user_id": 2, "score": 140, "strikes": 1, "spares": 0},
                             {"user_id": 3, "score": 145, "strikes": 0, "spares": 1}])
    _play(room_id, headers, [{"user_id": 3, "score": 250, "strikes": 8, "spares": 1}])
    lb = client.get(f"/api/rooms/{room_id}/leaderboard?by=wins", headers=headers).json()
    assert {e["user_id"]: e["wins"] for e in lb} == {1: 1, 2: 1, 3: 1}
    # Todos empatan a 1 victoria: comparten el puesto 1
    assert [e["rank"] for e in lb] == [1, 1, 1]


def test_tied_players_share_rank_and_non_players_get_none():
    room_id, headers = _setup_room_with_three_players()
    _play(room_id, headers, [{"user_id": 1, "score": 100, "strikes": 2, "spares": 0},
                             {"user_id": 2, "score": 90, "strikes": 2, "spares": 0}])
    assert _top(room_id, headers, "strikes") == [(1, 1), (2, 1), (3, None)]


def test_unknown_top_is_rejected():
    room_id, headers = _setup_room_with_two_players()
    assert client.get(f"/api/rooms/{room_id}/leaderboard?by=potato", headers=headers).status_code == 422


def _login(email, password="secreto123"):
    res = client.post("/api/auth/login", data={"username": email, "password": password})
    return {"Authorization": f"Bearer {res.json()['access_token']}"} if res.status_code == 200 else None


def _register(username, email=None):
    client.post("/api/auth/register", json={"email": email or f"{username}@test.com", "username": username,
                                            "password": "secreto123", "full_name": username.title()})


def test_update_name_and_phone():
    _register("perfil")
    headers = _login("perfil@test.com")
    res = client.patch("/api/users/me", json={"full_name": "  Nombre Nuevo ", "phone_number": "600111222"}, headers=headers)
    assert res.status_code == 200, res.text
    me = client.get("/api/users/me", headers=headers).json()
    assert me["full_name"] == "Nombre Nuevo" and me["phone_number"] == "600111222"
    # Vaciar el teléfono lo borra
    client.patch("/api/users/me", json={"phone_number": ""}, headers=headers)
    assert client.get("/api/users/me", headers=headers).json()["phone_number"] is None


def test_change_username_returns_working_token():
    _register("viejo")
    headers = _login("viejo@test.com")
    res = client.patch("/api/users/me", json={"username": "nuevo"}, headers=headers)
    assert res.status_code == 200, res.text
    new_headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
    assert client.get("/api/users/me", headers=new_headers).json()["username"] == "nuevo"


def test_username_must_be_unique_and_valid():
    _register("uno"); _register("dos")
    headers = _login("dos@test.com")
    assert client.patch("/api/users/me", json={"username": "uno"}, headers=headers).status_code == 400
    assert client.patch("/api/users/me", json={"username": "con espacio"}, headers=headers).status_code == 422
    assert client.patch("/api/users/me", json={"username": "ab"}, headers=headers).status_code == 422
    assert client.patch("/api/users/me", json={"full_name": "   "}, headers=headers).status_code == 422


def test_change_email_requires_current_password():
    _register("correo"); _register("otro")
    headers = _login("correo@test.com")
    assert client.patch("/api/users/me", json={"email": "nuevo@test.com"}, headers=headers).status_code == 400
    assert client.patch("/api/users/me", json={"email": "nuevo@test.com", "current_password": "mal"}, headers=headers).status_code == 400
    assert client.patch("/api/users/me", json={"email": "otro@test.com", "current_password": "secreto123"}, headers=headers).status_code == 400
    assert client.patch("/api/users/me", json={"email": "no-es-correo", "current_password": "secreto123"}, headers=headers).status_code == 422
    res = client.patch("/api/users/me", json={"email": "nuevo@test.com", "current_password": "secreto123"}, headers=headers)
    assert res.status_code == 200, res.text
    assert _login("nuevo@test.com") is not None
    assert _login("correo@test.com") is None


def test_profile_password_reset_sends_link_to_own_email(sent_resets):
    _register("olvido")
    headers = _login("olvido@test.com")
    res = client.post("/api/users/me/password-reset", headers=headers)
    assert res.status_code == 200 and "olvido@test.com" in res.json()["message"]
    token = sent_resets[0][1]
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "nueva-clave"}).status_code == 200
    assert _login("olvido@test.com", "nueva-clave") is not None


def test_rejected_update_changes_nothing():
    _register("entero")
    headers = _login("entero@test.com")
    # El usuario es válido pero el correo falla por falta de contraseña: no se guarda nada
    res = client.patch("/api/users/me", json={"username": "cambiado", "email": "x@test.com"}, headers=headers)
    assert res.status_code == 400
    assert client.get("/api/users/me", headers=headers).json()["username"] == "entero"


def test_password_change_closes_other_sessions(sent_resets):
    _register("sesion")
    old = _login("sesion@test.com")
    client.post("/api/auth/forgot-password", json={"email": "sesion@test.com"})
    client.post("/api/auth/reset-password", json={"token": sent_resets[0][1], "new_password": "otra-clave-1"})
    assert client.get("/api/users/me", headers=old).status_code == 401
    assert client.get("/api/users/me", headers=_login("sesion@test.com", "otra-clave-1")).status_code == 200


def test_reset_link_is_single_use(sent_resets):
    _register("unavez")
    client.post("/api/auth/forgot-password", json={"email": "unavez@test.com"})
    token = sent_resets[0][1]
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "clave-nueva-1"}).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "clave-nueva-2"}).status_code == 400


def test_one_reset_email_per_minute(sent_resets):
    _register("spam")
    headers = _login("spam@test.com")
    assert client.post("/api/users/me/password-reset", headers=headers).status_code == 200
    assert client.post("/api/users/me/password-reset", headers=headers).status_code == 429
    # Por «¿Has olvidado tu contraseña?» la respuesta es la misma, pero no se manda otro correo
    assert client.post("/api/auth/forgot-password", json={"email": "spam@test.com"}).status_code == 200
    assert len(sent_resets) == 1


def test_password_endpoints_refuse_when_emails_are_off(monkeypatch):
    from app.routers import auth as auth_router
    monkeypatch.setattr(auth_router, "emails_enabled", lambda: False)
    _register("sincorreo")
    assert client.post("/api/auth/forgot-password", json={"email": "sincorreo@test.com"}).status_code == 503
    assert client.post("/api/users/me/password-reset", headers=_login("sincorreo@test.com")).status_code == 503


def test_passwords_need_8_characters(sent_resets):
    res = client.post("/api/auth/register", json={"email": "corta@test.com", "username": "corta", "password": "1234567", "full_name": "C"})
    assert res.status_code == 422
    _register("corta2")
    client.post("/api/auth/forgot-password", json={"email": "corta2@test.com"})
    assert client.post("/api/auth/reset-password", json={"token": sent_resets[0][1], "new_password": ""}).status_code == 422


def test_reset_email_uses_app_url_and_escapes_names(monkeypatch):
    from app.services import email as email_service
    sent = []
    monkeypatch.setattr(email_service, "SMTP_HOST", "smtp.example")
    monkeypatch.setattr(email_service.smtplib, "SMTP", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no SMTP en tests")))
    monkeypatch.setattr(email_service, "send_email", lambda to, subject, text, html: sent.append((text, html)))
    email_service.send_reset_password_email("a@test.com", '<a href="http://malo">pulsa</a>', "TOKEN123")
    text, html = sent[0]
    assert "https://bolos.example/reset-password?token=TOKEN123" in text
    assert '<a href="http://malo">' not in html and "&lt;a href=" in html


def test_most_fit_compares_last_three_with_own_average():
    room_id, headers = _setup_room_with_two_players()
    for s in (100, 110, 160, 170, 180):          # media 144, últimas 3 = 170 → +26
        _play(room_id, headers, [{"user_id": 1, "score": s}])
    for s in (200, 200, 190, 180):               # media 192,5, últimas 3 = 190 → -2,5
        _play(room_id, headers, [{"user_id": 2, "score": s}])
    fit = client.get(f"/api/rooms/{room_id}/stats", headers=headers).json()["records"]["most_fit"]
    assert fit["username"] == "jugadora" and fit["improvement"] == 26.0





# ---------------- Logros ----------------
from datetime import datetime as _dt, timezone as _tz, timedelta as _td
from zoneinfo import ZoneInfo as _Zone
from app import achievements as ach_engine

STRIKE_FRAMES = [{"roll1": "X", "roll2": "", "roll3": ""}] * 3 + [{"roll1": "9", "roll2": "/", "roll3": ""}] * 6 + [{"roll1": "8", "roll2": "/", "roll3": "7"}]


def _play_at(room_id, headers, scores, local):
    """Guarda una partida y le pone una hora local concreta (la base de datos guarda UTC)."""
    res = client.post(f"/api/rooms/{room_id}/games", json={"scores": scores}, headers=headers)
    assert res.status_code == 200, res.text
    utc = local.replace(tzinfo=_Zone("Europe/Madrid")).astimezone(_tz.utc).replace(tzinfo=None)
    db = TestingSessionLocal()
    try:
        db.query(models.Game).filter(models.Game.id == res.json()["id"]).update({"played_at": utc})
        db.query(models.UserAchievement).delete()   # se recalculan con la hora buena
        db.commit()
        for uid in {sc["user_id"] for sc in scores}:
            ach_engine.sync_achievements(uid, db, notified=True)
    finally:
        db.close()
    return res.json()


def _ach(headers, user_id=None):
    url = "/api/users/me/achievements" if user_id is None else f"/api/users/{user_id}/achievements"
    res = client.get(url, headers=headers)
    assert res.status_code == 200, res.text
    return {a["id"]: a for a in res.json()["achievements"]}


def test_achievements_levels_progress_and_details():
    room_id, headers = _setup_room_with_two_players()
    _play(room_id, headers, [{"user_id": 1, "score": 205, "strikes": 3, "spares": 7, "frames_data": STRIKE_FRAMES},
                             {"user_id": 2, "score": 120, "strikes": 1, "spares": 2}])
    page = client.get("/api/users/me/achievements", headers=headers).json()
    assert page["user"]["username"] == "jugadora" and page["total"] == len(ach_engine.ACHIEVEMENTS)
    a = {x["id"]: x for x in page["achievements"]}
    assert a["first_game"]["unlocked"] and a["first_game"]["unlocked_at"].endswith("Z")
    assert a["aim"]["level"] == 2 and a["aim"]["level_name"] == "Club de los 200" and a["aim"]["goal"] == 250
    assert a["strike_chain"]["level_name"] == "Turkey" and a["clean_game"]["unlocked"] and a["strong_start"]["unlocked"]
    assert a["winner"]["level"] == 1 and a["sweeper"]["unlocked"]
    assert not a["regular"]["unlocked"] and a["regular"]["progress"] == 1 and a["regular"]["goal"] == 10
    assert [t["goal"] for t in a["regular"]["tiers"]] == [10, 50, 100]
    assert a["first_game"]["rarity"] == 100.0           # los 2 jugadores la tienen
    assert a["perfect"]["rarity"] == 0.0


def test_frame_detail_metrics():
    m = ach_engine.frame_detail_metrics([{"roll1": "-", "roll2": "/", "roll3": ""}] + [{"roll1": "X", "roll2": "", "roll3": ""}] * 8
                                        + [{"roll1": "X", "roll2": "X", "roll3": "X"}])
    assert m["heroic"] == 1 and m["gutter"] == 1 and m["no_gutter"] == 0
    assert m["golden_finish"] == 1 and m["strike_run"] == 11 and m["clean"] == 1 and m["strong_start"] == 0


def test_time_based_achievements_use_local_time():
    room_id, headers = _setup_room_with_two_players()
    _play_at(room_id, headers, [{"user_id": 1, "score": 120}], _dt(2026, 11, 13, 23, 30))   # viernes 13, 23:30
    _play_at(room_id, headers, [{"user_id": 1, "score": 120}], _dt(2026, 11, 20, 16, 30))   # 16:30
    a = _ach(headers)
    assert a["night_owl"]["unlocked"] and a["friday_13"]["unlocked"] and a["early_bird"]["unlocked"]


def test_marathon_counts_games_after_midnight_in_the_same_night():
    room_id, headers = _setup_room_with_two_players()
    for h, m in [(20, 0), (21, 0), (22, 0), (23, 0)]:
        _play_at(room_id, headers, [{"user_id": 1, "score": 120}], _dt(2026, 11, 6, h, m))
    assert not _ach(headers)["marathon"]["unlocked"]
    _play_at(room_id, headers, [{"user_id": 1, "score": 120}], _dt(2026, 11, 7, 0, 30))
    a = _ach(headers)
    assert a["marathon"]["unlocked"] and a["night_owl"]["unlocked"]


def test_secret_achievements_hidden_until_someone_gets_them():
    room_id, headers = _setup_room_with_two_players()
    headers_b = _login("b@test.com")
    assert _ach(headers_b)["epic_flop"]["hidden"] and _ach(headers_b)["epic_flop"]["title"] == "Logro oculto"
    _play(room_id, headers, [{"user_id": 1, "score": 40}, {"user_id": 2, "score": 150}])
    b = _ach(headers_b)["epic_flop"]
    assert not b["hidden"] and not b["unlocked"] and b["title"] == "Torta épica" and b["rarity"] == 50.0


def test_new_achievements_are_announced_once():
    room_id, headers = _setup_room_with_two_players()
    res = client.post(f"/api/rooms/{room_id}/games", headers=headers, json={"scores": [
        {"user_id": 1, "score": 210, "strikes": 5, "spares": 3}, {"user_id": 2, "score": 110, "strikes": 0, "spares": 2}]})
    new = res.json()["new_achievements"]
    assert {(n["user_id"], n["id"]) for n in new} >= {(1, "first_game"), (1, "winner"), (1, "strike_rain"), (2, "first_game"), (2, "club_100")}
    # Con 210 puntos se ganan a la vez el bronce y la plata de «Puntería»
    assert {(n["level"], n["title"]) for n in new if n["id"] == "aim"} == {(1, "Buena tarde"), (2, "Club de los 200")}
    # Quien guarda la partida ya los ha visto; el otro jugador los ve la próxima vez, una sola vez
    assert client.get("/api/users/me/achievements/unseen", headers=headers).json() == []
    headers_b = _login("b@test.com")
    unseen = client.get("/api/users/me/achievements/unseen", headers=headers_b).json()
    by_time = {"night_owl", "early_bird", "friday_13"}   # dependen de la hora a la que corre el test
    assert {n["id"] for n in unseen} - by_time == {"first_game", "club_100"}
    assert client.get("/api/users/me/achievements/unseen", headers=headers_b).json() == []


def test_competition_achievements():
    room_id, headers = _setup_room_with_three_players()
    p = lambda *sc: _play(room_id, headers, [{"user_id": u, "score": s} for u, s in sc])
    p((1, 100), (2, 160), (3, 150))      # B lidera; A último
    p((1, 200), (2, 150), (3, 140))      # A gana por 50 tras quedar último y con el líder jugando
    p((1, 130), (2, 128))                # A gana por 2
    p((1, 130), (3, 120))                # A ya ha ganado a B y a C
    a = _ach(headers)
    for aid in ("blowout", "comeback", "giant_killer", "photo_finish", "beat_them_all"):
        assert a[aid]["unlocked"], aid
    assert a["win_streak"]["progress"] == 3 and a["win_streak"]["level_name"] == "Imparable"


def test_others_achievements_need_a_shared_room():
    room_id, headers = _setup_room_with_two_players()
    assert client.get("/api/users/2/achievements", headers=headers).json()["user"]["full_name"] == "B"
    _register("extrano")
    assert client.get("/api/users/3/achievements", headers=headers).status_code == 200   # cualquiera puede verlos
    assert client.get("/api/users/999/achievements", headers=headers).status_code == 404


def test_backfill_saves_existing_achievements_silently():
    room_id, headers = _setup_room_with_two_players()
    _play(room_id, headers, [{"user_id": 1, "score": 150}, {"user_id": 2, "score": 120}])
    db = TestingSessionLocal()
    try:
        db.query(models.UserAchievement).delete(); db.commit()
        assert ach_engine.backfill_achievements(db) == 2
        assert db.query(models.UserAchievement).count() > 0
        assert ach_engine.backfill_achievements(db) == 0         # solo la primera vez
    finally:
        db.close()
    assert client.get("/api/users/me/achievements/unseen", headers=_login("b@test.com")).json() == []


def test_dates_are_sent_in_utc():
    room_id, headers = _setup_room_with_two_players()
    _play(room_id, headers, [{"user_id": 1, "score": 150}])
    assert client.get(f"/api/rooms/{room_id}/games", headers=headers).json()[0]["played_at"].endswith("Z")


def test_solo_games_do_not_count_as_wins_for_achievements():
    room_id, headers = _setup_room_with_two_players()
    _play(room_id, headers, [{"user_id": 1, "score": 150}])
    assert not _ach(headers)["winner"]["unlocked"]


# ---------------- Notificaciones push ----------------
from app import push as push_mod, notifications as notif_mod


@pytest.fixture
def pushes(monkeypatch):
    """Activa las notificaciones con claves de prueba y guarda lo que se enviaría: [(endpoint, payload)]."""
    sent = []
    monkeypatch.setattr(push_mod, "VAPID_PUBLIC_KEY", "BPUBLICA")
    monkeypatch.setattr(push_mod, "VAPID_PRIVATE_KEY", "privada")
    monkeypatch.setattr(push_mod, "deliver", lambda sub, payload, ttl=0: sent.append((sub["endpoint"], payload)) or 201)
    return sent


def _subscribe(headers, name):
    res = client.post("/api/push/subscriptions", headers=headers, json={
        "endpoint": f"https://push.example/{name}", "keys": {"p256dh": "p" * 20, "auth": "a" * 16}})
    assert res.status_code == 200, res.text
    return res.json()


def _to(sent, name):
    return [p for e, p in sent if e == f"https://push.example/{name}"]


def test_push_config_disabled_without_keys():
    assert client.get("/api/push/config").json() == {"enabled": False, "public_key": None}


def test_subscriptions_settings_and_test_message(pushes):
    _register("movil")
    h = _login("movil@test.com")
    assert client.get("/api/push/config").json() == {"enabled": True, "public_key": "BPUBLICA"}
    assert client.post("/api/push/test", headers=h).status_code == 400          # aún sin dispositivos
    assert _subscribe(h, "movil")["devices"] == 1
    assert _subscribe(h, "movil")["devices"] == 1                               # el mismo navegador no se duplica
    assert client.post("/api/push/test", headers=h).json()["sent"] == 1
    assert _to(pushes, "movil")[0]["title"] == "🎳 ¡Funciona!"
    s = client.get("/api/push/settings", headers=h).json()
    assert s["devices"] == 1 and all(t["enabled"] for t in s["types"]) and len(s["types"]) == len(push_mod.TYPES)
    assert client.put("/api/push/settings", headers=h, json={"game": False}).json()["game"] is False
    assert client.put("/api/push/settings", headers=h, json={"inventado": True}).status_code == 422
    client.request("DELETE", "/api/push/subscriptions", headers=h, json={"endpoint": "https://push.example/movil"})
    assert client.get("/api/push/settings", headers=h).json()["devices"] == 0


def test_same_browser_moves_to_the_new_account(pushes):
    _register("uno"); _register("dos")
    _subscribe(_login("uno@test.com"), "compartido")
    _subscribe(_login("dos@test.com"), "compartido")
    assert client.get("/api/push/settings", headers=_login("uno@test.com")).json()["devices"] == 0
    assert client.get("/api/push/settings", headers=_login("dos@test.com")).json()["devices"] == 1


def test_game_notifications(pushes):
    room_id, ha = _setup_room_with_three_players()        # A (propietario, apunta), B y C
    hb, hc = _login("b@test.com"), _login("c@test.com")
    _subscribe(ha, "a"); _subscribe(hb, "b"); _subscribe(hc, "c")
    _play(room_id, ha, [{"user_id": 1, "score": 150}, {"user_id": 3, "score": 140}])   # C ya tiene partidas
    pushes.clear()
    # A sigue con 150 de media; B entra con 275 de puntuación y deja a C del 2.º al 3.º puesto
    _play(room_id, ha, [{"user_id": 1, "score": 150}, {"user_id": 2, "score": 210, "strikes": 5, "spares": 3, "nickname": "Pro"}])
    b = {p["type"]: p for p in _to(pushes, "b")}
    assert "hiciste 210 puntos y quedaste 1.º de 2" in b["game"]["body"] and b["game"]["url"] == f"/rooms/{room_id}"
    assert b["achievement"]["title"].endswith("¡Logro desbloqueado!")
    assert "«Pro»" in b["nickname"]["body"]
    assert b["record"]["title"].startswith("🏆 ¡Has batido el récord")
    # C no ha jugado, pero B le ha adelantado en el top y se ha batido el récord de la sala
    c = {p["type"]: p for p in _to(pushes, "c")}
    assert c["ranking"]["title"].startswith("📉 Te han adelantado") and "jugadorb te ha adelantado" in c["ranking"]["body"]
    assert "jugadorb ha hecho 210 puntos" in c["record"]["body"]
    assert _to(pushes, "a") == []                      # quien apunta la partida no recibe avisos de ella


def test_notification_settings_are_respected(pushes):
    room_id, ha = _setup_room_with_two_players()
    hb = _login("b@test.com")
    _subscribe(hb, "b")
    client.put("/api/push/settings", headers=hb, json={"game": False, "achievement": False})
    _play(room_id, ha, [{"user_id": 1, "score": 120}, {"user_id": 2, "score": 110}])
    assert {p["type"] for p in _to(pushes, "b")} <= {"ranking", "record", "nickname"}
    assert not any(p["type"] in ("game", "achievement") for p in _to(pushes, "b"))


def test_expired_subscriptions_are_removed(monkeypatch, pushes):
    _register("viejo")
    h = _login("viejo@test.com")
    _subscribe(h, "viejo")
    monkeypatch.setattr(push_mod, "deliver", lambda sub, payload, ttl=0: 410)
    assert client.post("/api/push/test", headers=h).json() == {"sent": 0, "failed": 1, "removed": 1}
    assert client.get("/api/push/settings", headers=h).json()["devices"] == 0


def test_room_notifications(pushes):
    room_id, ha = _setup_room_with_two_players()
    _register("nuevo")
    hn = _login("nuevo@test.com")
    _subscribe(hn, "nuevo")
    client.post(f"/api/rooms/{room_id}/members", json={"username": "nuevo"}, headers=ha)
    client.patch(f"/api/rooms/{room_id}/members/3", json={"role": "EDITOR"}, headers=ha)
    titles = [p["title"] for p in _to(pushes, "nuevo")]
    assert titles == ["🚪 Te han añadido a Media", "✏️ Ahora eres editor en Media"]


def test_reminder_settings_and_sending(pushes):
    room_id, ha = _setup_room_with_two_players()
    hb = _login("b@test.com")
    _subscribe(hb, "b")
    assert client.put(f"/api/rooms/{room_id}/reminder", headers=hb, json={"weekday": 3, "time": "20:00"}).status_code == 403
    assert client.put(f"/api/rooms/{room_id}/reminder", headers=ha, json={"weekday": 3, "time": "25:00"}).status_code == 422
    assert client.put(f"/api/rooms/{room_id}/reminder", headers=ha, json={"weekday": 3, "time": "20:00"}).json() == {"weekday": 3, "time": "20:00"}
    assert client.get(f"/api/rooms/{room_id}/reminder", headers=hb).json()["time"] == "20:00"
    db = TestingSessionLocal()
    try:
        utc = lambda h, m: _dt(2026, 12, 3, h, m, tzinfo=_Zone("Europe/Madrid")).astimezone(_tz.utc).replace(tzinfo=None)  # jueves
        assert notif_mod.send_reminders(db, utc(17, 30)) == 0          # aún falta más de 2 horas
        assert notif_mod.send_reminders(db, utc(18, 5)) == 1
        assert notif_mod.send_reminders(db, utc(18, 30)) == 0          # solo una vez al día
    finally:
        db.close()
    assert [p["body"] for p in _to(pushes, "b")] == ["Media · a las 20:00. ¡Nos vemos en la bolera!"]


def test_night_winner_is_announced_after_the_session(pushes):
    room_id, ha = _setup_room_with_two_players()
    hb = _login("b@test.com")
    _subscribe(ha, "a"); _subscribe(hb, "b")
    db = TestingSessionLocal()
    try:
        _play_at(room_id, ha, [{"user_id": 1, "score": 100}, {"user_id": 2, "score": 150}], _dt(2026, 11, 26, 21, 0))
        assert notif_mod.announce_nights(db, _dt(2026, 11, 26, 23, 0)) == 0   # primera vez: solo marca lo antiguo
        _play_at(room_id, ha, [{"user_id": 1, "score": 200}, {"user_id": 2, "score": 120}], _dt(2026, 12, 3, 21, 0))
        _play_at(room_id, ha, [{"user_id": 1, "score": 180}, {"user_id": 2, "score": 130}], _dt(2026, 12, 3, 22, 0))
        last = _dt(2026, 12, 3, 21, 0)       # 22:00 en Madrid = 21:00 UTC
        assert notif_mod.announce_nights(db, last + _td(minutes=60)) == 0      # la noche sigue
        assert notif_mod.announce_nights(db, last + _td(minutes=95)) == 1
        assert notif_mod.announce_nights(db, last + _td(minutes=200)) == 0     # ya anunciada
    finally:
        db.close()
    a, b = _to(pushes, "a")[-1], _to(pushes, "b")[-1]
    assert a["title"] == "👑 ¡Has ganado la noche en Media!" and a["type"] == "night"
    assert b["title"] == "👑 jugadora gana la noche en Media" and b["body"] == "Tú quedaste 2.º de 2 el jueves."


def test_resubscribe_keeps_the_owner(pushes):
    _register("renueva")
    h = _login("renueva@test.com")
    _subscribe(h, "vieja")
    res = client.post("/api/push/resubscribe", json={"old_endpoint": "https://push.example/vieja", "subscription": {
        "endpoint": "https://push.example/nueva", "keys": {"p256dh": "q" * 20, "auth": "b" * 16}}})
    assert res.status_code == 200
    client.post("/api/push/test", headers=h)
    assert _to(pushes, "nueva") and not _to(pushes, "vieja")


# ---------- próxima partida ----------
def _future(days=2, hour=20, minute=30):
    """Fecha futura en hora de Madrid, con zona, como la manda el móvil."""
    base = _dt.now(_Zone("Europe/Madrid")) + _td(days=days)
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


def test_when_text_in_spanish():
    now = _dt(2026, 12, 3, 12, 0)                                  # jueves
    at = lambda d, h, m: _dt(2026, 12, d, h, m, tzinfo=_Zone("Europe/Madrid")).astimezone(_tz.utc).replace(tzinfo=None)
    assert notif_mod.when_text(at(3, 20, 30), now) == "hoy a las 20:30"
    assert notif_mod.when_text(at(4, 21, 0), now) == "mañana a las 21:00"
    assert notif_mod.when_text(at(5, 18, 15), now) == "el sábado a las 18:15"
    assert notif_mod.when_text(at(12, 20, 0), now) == "el sábado 12 de diciembre a las 20:00"


def test_editors_schedule_the_next_game_and_the_room_is_notified(pushes):
    room_id, ha = _setup_room_with_three_players()                 # A propietario, B y C
    hb, hc = _login("b@test.com"), _login("c@test.com")
    _subscribe(ha, "a"); _subscribe(hb, "b"); _subscribe(hc, "c")
    client.patch(f"/api/rooms/{room_id}/members/2", json={"role": "EDITOR"}, headers=ha)
    client.patch(f"/api/rooms/{room_id}/members/3", json={"role": "VIEWER"}, headers=ha)
    pushes.clear()
    assert client.get(f"/api/rooms/{room_id}/next-game", headers=hc).json() is None
    when = _future()
    body = {"starts_at": when.isoformat(), "place": "  Bowling Center  ", "note": "Reservad pista"}
    assert client.put(f"/api/rooms/{room_id}/next-game", headers=hc, json=body).status_code == 403   # lector
    res = client.put(f"/api/rooms/{room_id}/next-game", headers=hb, json=body)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["place"] == "Bowling Center" and data["created_by"] == "jugadorb"
    assert data["starts_at"] == when.astimezone(_tz.utc).strftime("%Y-%m-%dT%H:%M:00Z")
    assert client.get(f"/api/rooms/{room_id}/next-game", headers=hc).json()["note"] == "Reservad pista"
    # Avisa a todos menos a quien la fija
    assert _to(pushes, "b") == []
    for name in ("a", "c"):
        (p,) = _to(pushes, name)
        assert p["type"] == "schedule" and p["title"].startswith("📅 Bolos ") and p["title"].endswith("a las 20:30")
        assert p["body"] == "jugadorb ha fijado la próxima partida de Media · Bowling Center." and p["url"] == f"/rooms/{room_id}"


def test_changing_the_time_notifies_but_editing_the_note_does_not(pushes):
    room_id, ha = _setup_room_with_two_players()
    hb = _login("b@test.com")
    _subscribe(hb, "b")
    client.put(f"/api/rooms/{room_id}/next-game", headers=ha, json={"starts_at": _future().isoformat()})
    client.put(f"/api/rooms/{room_id}/next-game", headers=ha, json={"starts_at": _future().isoformat(), "note": "Llevad calcetines"})
    client.put(f"/api/rooms/{room_id}/next-game", headers=ha, json={"starts_at": _future(hour=21, minute=0).isoformat(), "note": "Llevad calcetines"})
    titles = [p["title"] for p in _to(pushes, "b")]
    assert len(titles) == 2 and titles[0].startswith("📅") and titles[1].startswith("🔁 Cambio: bolos ") and titles[1].endswith("21:00")
    assert client.request("DELETE", f"/api/rooms/{room_id}/next-game", headers=ha).status_code == 204
    assert _to(pushes, "b")[-1]["title"].startswith("❌ Cancelada la partida de ")
    assert client.get(f"/api/rooms/{room_id}/next-game", headers=hb).json() is None
    assert client.request("DELETE", f"/api/rooms/{room_id}/next-game", headers=ha).status_code == 404


def test_next_game_must_be_in_the_future():
    room_id, ha = _setup_room_with_two_players()
    past = (_dt.now(_tz.utc) - _td(minutes=5)).isoformat()
    assert client.put(f"/api/rooms/{room_id}/next-game", headers=ha, json={"starts_at": past}).status_code == 422
    far = (_dt.now(_tz.utc) + _td(days=400)).isoformat()
    assert client.put(f"/api/rooms/{room_id}/next-game", headers=ha, json={"starts_at": far}).status_code == 422
    assert client.put(f"/api/rooms/{room_id}/next-game", headers=ha, json={"starts_at": _future().isoformat(), "place": "x" * 81}).status_code == 422
    _register("ajeno")
    assert client.get(f"/api/rooms/{room_id}/next-game", headers=_login("ajeno@test.com")).status_code == 403


def test_scheduled_game_reminder_replaces_the_weekly_one(pushes):
    room_id, ha = _setup_room_with_two_players()
    hb = _login("b@test.com")
    _subscribe(hb, "b")
    when = _future(days=3, hour=19, minute=0)
    client.put(f"/api/rooms/{room_id}/reminder", headers=ha, json={"weekday": when.weekday(), "time": "20:00"})
    client.put(f"/api/rooms/{room_id}/next-game", headers=ha, json={"starts_at": when.isoformat(), "place": "Bolera"})
    pushes.clear()
    start = when.astimezone(_tz.utc).replace(tzinfo=None)
    db = TestingSessionLocal()
    try:
        assert notif_mod.send_game_reminders(db, start - _td(hours=3)) == 0     # demasiado pronto
        assert notif_mod.send_game_reminders(db, start - _td(minutes=110)) == 1
        assert notif_mod.send_game_reminders(db, start - _td(minutes=60)) == 0  # solo una vez
        # El recordatorio semanal de ese mismo día (20:00) ya no sale: lo ha sustituido el de la partida
        assert notif_mod.send_reminders(db, start + _td(minutes=10)) == 0
    finally:
        db.close()
    assert [p["body"] for p in _to(pushes, "b")] == ["Media · a las 19:00 en Bolera. ¡Nos vemos en la bolera!"]


# ---------- estilos ----------
from app import themes as themes_mod


def test_theme_is_saved_in_the_account_and_sets_the_cookie():
    _register("estilo")
    h = _login("estilo@test.com")
    res = client.get("/api/users/me/theme", headers=h)
    assert res.json()["theme"] == "clasico" and len(res.json()["themes"]) == len(themes_mod.THEMES)
    res = client.put("/api/users/me/theme", headers=h, json={"theme": "comic"})
    assert res.status_code == 200 and res.json()["theme"] == "comic"
    assert "bc_theme=comic" in res.headers.get("set-cookie", "")
    assert client.get("/api/users/me/theme", headers=h).json()["theme"] == "comic"
    assert client.put("/api/users/me/theme", headers=h, json={"theme": "inventado"}).status_code == 422
    assert client.get("/api/users/me/theme").status_code == 401


@pytest.mark.parametrize("theme_id", list(themes_mod.THEMES))
def test_every_page_renders_in_every_theme(theme_id):
    client.cookies.set("bc_theme", theme_id)
    try:
        for url in ["/", "/register", "/forgot-password", "/reset-password?token=x", "/rooms", "/rooms/1",
                    "/rooms/1/games/new", "/profile", "/profile/achievements", "/players/2/achievements", "/extra", "/billar",
                    "/billar/nuevo", "/billar/1", "/players/2"]:
            res = client.get(url)
            assert res.status_code == 200, (theme_id, url)
            assert f"theme-{theme_id}" in res.text and f"/static/css/themes/{theme_id}.css" in res.text, (theme_id, url)
            assert "BowlingClub" in res.text
    finally:
        client.cookies.clear()


def test_unknown_theme_cookie_falls_back_to_classic():
    client.cookies.set("bc_theme", "<script>")
    try:
        res = client.get("/rooms")
        assert "theme-clasico" in res.text and "<script>.css" not in res.text
    finally:
        client.cookies.clear()


def test_leaderboard_includes_the_latest_nickname():
    room_id, ha = _setup_room_with_two_players()
    _play(room_id, ha, [{"user_id": 2, "score": 120, "nickname": "Primero"}])
    _play(room_id, ha, [{"user_id": 2, "score": 130, "nickname": "Segundo"}])
    lb = {e["user_id"]: e for e in client.get(f"/api/rooms/{room_id}/leaderboard", headers=ha).json()}
    assert lb[2]["nickname"] == "Segundo" and lb[1]["nickname"] is None


@pytest.mark.parametrize("theme_id", list(themes_mod.THEMES))
def test_bottom_bar_has_billar_and_extra_around_the_plus(theme_id):
    client.cookies.set("bc_theme", theme_id)
    try:
        html = client.get("/rooms").text
        nav = html[html.rindex("<nav"):]
        order = [nav.index(h) for h in ('href="/rooms"', 'href="/billar"', 'href="/rooms?nueva=1"', 'href="/extra"', 'href="/profile"')]
        assert order == sorted(order), theme_id
        for label in ("Billar", "Extra"):
            assert f">{label}</a>" in nav or f">{label}</span>" in nav or f"{label}\n" in nav, (theme_id, label)
        assert 'href="/extra" role="menuitem"' not in html          # ya no está en el menú del avatar
        assert 'href="/rooms" aria-current="page"' in nav            # en Salas se marca Salas
        billar = client.get("/billar").text
        bnav = billar[billar.rindex("<nav"):]
        assert 'href="/billar" aria-current="page"' in bnav and 'href="/rooms" aria-current' not in bnav, theme_id
        assert 'href="/billar/nuevo" aria-label="Crear duelo"' in bnav, theme_id   # el + crea un duelo
        assert "duelsList()" in billar and "próximamente" not in billar.lower()
        duel = client.get("/billar/7").text
        dnav = duel[duel.rindex("<nav"):]
        assert 'href="#apuntar" aria-label="Apuntar partida"' in dnav and "duelDetail(7)" in duel, theme_id
        assert "Apuntar partida" in duel and "¿Cuándo fue la batalla?" in duel
        new = client.get("/billar/nuevo").text
        assert "duelCreate()" in new and "Equipo" in new and "Buscar jugador" in new
        assert 'href="/extra" aria-current="page"' in client.get("/extra").text
        assert 'href="/profile" aria-current="page"' in client.get("/profile").text
    finally:
        client.cookies.clear()


# ---------- billar ----------
def _billar_players():
    for n in ("vic", "dan", "lau", "mar", "ajeno"):
        _register(n)
    return {n: _login(f"{n}@test.com") for n in ("vic", "dan", "lau", "mar", "ajeno")}


def _uid(h):
    return client.get("/api/users/me", headers=h).json()["id"]


def test_search_users_by_username_or_name():
    hs = _billar_players()
    res = client.get("/api/users/search?q=da", headers=hs["vic"]).json()
    assert [u["username"] for u in res] == ["dan"] and set(res[0]) == {"id", "username", "full_name"}
    assert client.get("/api/users/search?q=d", headers=hs["vic"]).json() == []          # al menos 2 letras
    assert client.get("/api/users/search?q=@LAU", headers=hs["vic"]).json()[0]["username"] == "lau"


def test_duel_one_vs_one_with_games_dates_and_last_deletion():
    hs = _billar_players()
    v, d = _uid(hs["vic"]), _uid(hs["dan"])
    duel = client.post("/api/duels", headers=hs["vic"], json={"team_a": [v], "team_b": [d]}).json()
    assert duel["name"] is None and [p["id"] for p in duel["team_a"]] == [v] and duel["games"] == []
    # Al otro jugador ya le aparece en su lista; a alguien de fuera no
    assert [x["id"] for x in client.get("/api/duels", headers=hs["dan"]).json()] == [duel["id"]]
    assert client.get("/api/duels", headers=hs["ajeno"]).json() == []
    assert client.get(f"/api/duels/{duel['id']}", headers=hs["ajeno"]).status_code == 403
    url = f"/api/duels/{duel['id']}/games"
    now = _dt.now(_tz.utc)
    assert client.post(url, headers=hs["vic"], json={"result": "A", "reason": "ALL", "played_at": (now - _td(days=40)).isoformat()}).status_code == 200
    assert client.post(url, headers=hs["dan"], json={"result": "B", "reason": "BLACK", "played_at": (now - _td(days=2)).isoformat()}).status_code == 200
    res = client.post(url, headers=hs["dan"], json={"result": "DRAW", "reason": "ALL", "played_at": (now - _td(days=10)).isoformat()})
    data = res.json()
    assert data["wins_a"] == 1 and data["wins_b"] == 1 and data["draws"] == 1 and data["games_played"] == 3
    # Ordenadas por fecha de juego, de la más reciente a la más antigua; el empate no guarda motivo
    assert [g["result"] for g in data["games"]] == ["B", "DRAW", "A"] and data["games"][1]["reason"] is None
    assert data["games"][0]["recorded_by"] == "dan"
    # No se pueden apuntar partidas futuras ni victorias sin motivo
    assert client.post(url, headers=hs["vic"], json={"result": "A", "reason": "ALL", "played_at": (now + _td(hours=1)).isoformat()}).status_code == 422
    assert client.post(url, headers=hs["vic"], json={"result": "A", "played_at": now.isoformat()}).status_code == 422
    assert client.post(url, headers=hs["ajeno"], json={"result": "A", "reason": "ALL", "played_at": now.isoformat()}).status_code == 403
    # Borrar la última apuntada (el empate), aunque no sea la más reciente por fecha
    data = client.request("DELETE", f"{url}/last", headers=hs["vic"]).json()
    assert data["draws"] == 0 and [g["result"] for g in data["games"]] == ["B", "A"]


def test_duel_teams_validation_and_names():
    hs = _billar_players()
    v, d, l, m = (_uid(hs[n]) for n in ("vic", "dan", "lau", "mar"))
    duel = client.post("/api/duels", headers=hs["vic"], json={"name": "  Los del jueves ", "team_a": [v, l], "team_b": [d, m]}).json()
    assert duel["name"] == "Los del jueves" and len(duel["team_a"]) == 2 and len(duel["team_b"]) == 2
    assert client.post("/api/duels", headers=hs["vic"], json={"team_a": [v], "team_b": [v]}).status_code == 422
    assert client.post("/api/duels", headers=hs["vic"], json={"team_a": [v], "team_b": []}).status_code == 422
    assert client.post("/api/duels", headers=hs["vic"], json={"team_a": [v], "team_b": [9999]}).status_code == 422
    # Quien lo crea lo ve aunque no juegue
    other = client.post("/api/duels", headers=hs["vic"], json={"team_a": [l], "team_b": [m]}).json()
    assert client.get(f"/api/duels/{other['id']}", headers=hs["vic"]).status_code == 200
    assert client.request("DELETE", f"/api/duels/{other['id']}/games/last", headers=hs["vic"]).status_code == 404


# ---------- usuarios ----------
def test_username_rules_apply_when_registering_and_ignore_case():
    bad = {"email": "malo@test.com", "password": "secreto123", "full_name": "Malo"}
    for name in ("con espacio", "ab", "x" * 31, "ñandú"):
        assert client.post("/api/auth/register", json={**bad, "username": name}).status_code == 422, name
    assert client.post("/api/auth/register", json={**bad, "username": "  Mayus.Cula ", "full_name": " Malo "}).status_code == 200
    # Mayúsculas y minúsculas son el mismo usuario: ni al registrarse ni al cambiarlo
    res = client.post("/api/auth/register", json={**bad, "email": "otro@test.com", "username": "mayus.cula"})
    assert res.status_code == 400 and "en uso" in res.json()["detail"]
    _register("cambia")
    h = _login("cambia@test.com")
    assert client.patch("/api/users/me", json={"username": "MAYUS.CULA"}, headers=h).status_code == 400
    assert client.patch("/api/users/me", json={"username": "Cambia"}, headers=h).status_code == 200   # el suyo, en otra forma


def test_invite_ignores_case_and_rooms_hide_contact_details():
    _register("dueno"); _register("Invitada", "invitada@test.com")
    h = _login("dueno@test.com")
    room_id = client.post("/api/rooms", json={"name": "Mayusculas"}, headers=h).json()["id"]
    assert client.post(f"/api/rooms/{room_id}/members", json={"username": "@invitada"}, headers=h).status_code == 200
    members = client.get(f"/api/rooms/{room_id}/members", headers=h).json()
    assert {m["user"]["username"] for m in members} == {"dueno", "Invitada"}
    assert all("email" not in m["user"] and "phone_number" not in m["user"] for m in members)


def test_anyone_can_see_a_public_profile_without_contact_details():
    _register("publico"); _register("curioso")
    h = _login("curioso@test.com")
    pid = client.get("/api/users/search?q=publico", headers=h).json()[0]["id"]
    prof = client.get(f"/api/users/{pid}", headers=h).json()
    assert prof["username"] == "publico" and prof["full_name"] == "Publico" and prof["games_played"] == 0
    assert "email" not in prof and "phone_number" not in prof
    assert client.get("/api/users/99999", headers=h).status_code == 404
    assert client.get(f"/api/users/{pid}").status_code == 401
    assert client.get("/api/users/me", headers=h).json()["username"] == "curioso"   # /me sigue siendo el suyo


@pytest.mark.parametrize("theme_id", list(themes_mod.THEMES))
def test_names_link_to_profiles_and_player_page_has_no_settings(theme_id):
    client.cookies.set("bc_theme", theme_id)
    try:
        room = client.get("/rooms/1").text
        assert "'/players/' + entry.user_id" in room and "entry.username" in room and "entry.full_name" not in room, theme_id
        player = client.get("/players/5").text
        assert "profileData(5)" in player and "achHref" in player
        assert "startEdit()" not in player and "requestPasswordReset" not in player
        duel = client.get("/billar/1").text
        assert 'x-html="aLinks"' in duel and 'x-html="bLinks"' in duel
    finally:
        client.cookies.clear()


def test_auth_forms_start_enabled():
    # Con Alpine, :disabled="false || ''" deja el botón desactivado: hay que forzar a booleano
    for url in ("/register", "/forgot-password", "/reset-password?token=x"):
        html = client.get(url).text
        assert 'type="submit"' in html and '|| success"' not in html, url
