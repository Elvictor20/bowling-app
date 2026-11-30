"""Estilos de la web. Cada persona elige el suyo en el menú del avatar y se guarda en su cuenta.

La web pinta cada pantalla con las plantillas de app/templates/themes/<estilo>/ (si un estilo no
tiene una pantalla propia, usa la del Clásico) y la hoja app/static/css/themes/<estilo>.css.
Como las páginas se sirven sin sesión (el token va en el navegador), el estilo viaja en la cookie
«bc_theme», que la propia web pone al iniciar sesión y al cambiar de estilo.
"""
from collections import OrderedDict

DEFAULT_THEME = "clasico"
COOKIE = "bc_theme"

_FONTS = "https://fonts.googleapis.com/css2?{}&display=swap"

THEMES = OrderedDict((t["id"], t) for t in [
    {"id": "clasico", "name": "Clásico", "description": "El de siempre, morado y oscuro",
     "color": "#0b0c10", "dark": True, "fonts": None},
    {"id": "neon", "name": "Neón", "description": "La bolera a oscuras, con luz negra",
     "color": "#140A30", "dark": True, "fonts": _FONTS.format("family=Monoton&family=Outfit:wght@400;500;600;700;800")},
    {"id": "cristal", "name": "Bola y cristal", "description": "Cristal esmerilado sobre una bola veteada",
     "color": "#0B1030", "dark": True, "fonts": _FONTS.format("family=Manrope:wght@400;500;600;700;800")},
    {"id": "cromos", "name": "Cromos", "description": "Cada jugador es un cromo, y el líder va en oro",
     "color": "#0E1726", "dark": True, "fonts": _FONTS.format("family=Anton&family=Archivo:wght@400;500;600;700")},
    {"id": "pista", "name": "Pista de madera", "description": "La pista vista desde arriba, de día",
     "color": "#E9CA9C", "dark": False, "fonts": _FONTS.format("family=Bricolage+Grotesque:opsz,wght@12..96,400;12..96,500;12..96,600;12..96,700;12..96,800")},
    {"id": "recreativa", "name": "Recreativa", "description": "Una máquina de los 80, con récords y niveles",
     "color": "#0C1B4D", "dark": True, "fonts": _FONTS.format("family=Press+Start+2P&family=Chakra+Petch:wght@500;600;700")},
    {"id": "comic", "name": "Cómic", "description": "Viñetas, trama de puntos y ¡zas!",
     "color": "#FFE14D", "dark": False, "fonts": _FONTS.format("family=Bangers&family=Rubik:wght@400;500;600;700;800")},
    {"id": "minimal", "name": "Minimal con bolos", "description": "Limpio y claro, con la bola camino de los 300",
     "color": "#F1F2F4", "dark": False, "fonts": _FONTS.format("family=Schibsted+Grotesk:wght@400;500;600;700;800;900")},
    {"id": "papel", "name": "Hoja de puntuación", "description": "Papel cuadriculado y boli, como en la bolera",
     "color": "#FBFBF8", "dark": False, "fonts": _FONTS.format("family=Kalam:wght@400;700&family=Barlow+Semi+Condensed:wght@500;600;700")},
])


def valid(theme_id) -> bool:
    return theme_id in THEMES


def from_request(request) -> str:
    theme_id = request.cookies.get(COOKIE)
    return theme_id if valid(theme_id) else DEFAULT_THEME


def public_list():
    return [{"id": t["id"], "name": t["name"], "description": t["description"]} for t in THEMES.values()]
