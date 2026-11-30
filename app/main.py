from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import FileResponse, HTMLResponse
import os
import asyncio
import logging
from contextlib import asynccontextmanager
from .database import engine, Base, SessionLocal
from .routers import auth, users, rooms, push as push_router
from .achievements import backfill_achievements
from .notifications import run_scheduled

Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app):
    # La primera vez que arranca con la tabla de logros vacía, guarda los ya conseguidos sin avisar
    db = SessionLocal()
    try:
        backfill_achievements(db)
    finally:
        db.close()
    task = asyncio.create_task(scheduled_loop())
    yield
    task.cancel()


def _run_scheduled_once():
    db = SessionLocal()
    try:
        run_scheduled(db)
    finally:
        db.close()


async def scheduled_loop():
    """Cada 5 minutos: ganador de las noches que han acabado y recordatorios del día de bolos."""
    while True:
        try:
            await asyncio.to_thread(_run_scheduled_once)
        except Exception:
            logging.getLogger(__name__).exception("Error en la tarea programada")
        await asyncio.sleep(300)


app = FastAPI(title="Bowling Manager API", lifespan=lifespan)

# Setup templates and static
current_dir = os.path.dirname(os.path.realpath(__file__))
app.mount("/static", StaticFiles(directory=os.path.join(current_dir, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(current_dir, "templates"))

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(rooms.router)
app.include_router(push_router.router)

# Web instalable: el service worker tiene que servirse desde la raíz para controlar toda la web
@app.get("/sw.js", include_in_schema=False)
async def service_worker():
    return FileResponse(os.path.join(current_dir, "static", "sw.js"), media_type="application/javascript",
                        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})

@app.get("/manifest.webmanifest", include_in_schema=False)
async def manifest():
    return FileResponse(os.path.join(current_dir, "static", "manifest.webmanifest"), media_type="application/manifest+json")

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse(request=request, name="login.html")

@app.get("/register", response_class=HTMLResponse)
async def get_register(request: Request):
    return templates.TemplateResponse(request=request, name="register.html")

@app.get("/forgot-password", response_class=HTMLResponse)
async def get_forgot_password(request: Request):
    return templates.TemplateResponse(request=request, name="forgot_password.html")

@app.get("/reset-password", response_class=HTMLResponse)
async def get_reset_password(request: Request):
    return templates.TemplateResponse(request=request, name="reset_password.html")

@app.get("/profile", response_class=HTMLResponse)
async def get_profile(request: Request):
    return templates.TemplateResponse(request=request, name="profile.html")

@app.get("/profile/achievements", response_class=HTMLResponse)
async def get_my_achievements_page(request: Request):
    return templates.TemplateResponse(request=request, name="achievements.html", context={"user_id": None})

@app.get("/players/{user_id}/achievements", response_class=HTMLResponse)
async def get_player_achievements_page(request: Request, user_id: int):
    return templates.TemplateResponse(request=request, name="achievements.html", context={"user_id": user_id})

@app.get("/rooms", response_class=HTMLResponse)
async def get_rooms(request: Request):
    return templates.TemplateResponse(request=request, name="rooms.html")

@app.get("/rooms/{room_id}", response_class=HTMLResponse)
async def get_room_detail(request: Request, room_id: int):
    return templates.TemplateResponse(request=request, name="room_detail.html", context={"room_id": room_id})

@app.get("/rooms/{room_id}/games/new", response_class=HTMLResponse)
async def get_new_game(request: Request, room_id: int):
    return templates.TemplateResponse(request=request, name="game_new.html", context={"room_id": room_id})
