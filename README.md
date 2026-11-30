# 🎳 Bowling App

[![Tests](https://github.com/Elvictor20/bowling-app/actions/workflows/tests.yml/badge.svg)](https://github.com/Elvictor20/bowling-app/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-green)](LICENSE)

Aplicación web para apuntar las partidas de bolos que juegas con tus amigos: crea una sala, registra las puntuaciones de cada partida y consulta el ranking, el historial y las estadísticas del grupo. Pensada para usarse desde el móvil en la propia bolera.

<p align="center">
  <img src="docs/screenshots/ranking.png" alt="Ranking de la sala" width="24%">
  <img src="docs/screenshots/nueva-partida.png" alt="Registro de una partida tirada a tirada" width="24%">
  <img src="docs/screenshots/historial.png" alt="Historial de partidas" width="24%">
  <img src="docs/screenshots/grafico.png" alt="Récords y evolución de puntuaciones" width="24%">
</p>

<p align="center"><sub>Capturas con datos de ejemplo.</sub></p>

## Funcionalidades

- **Salas**: cada grupo de amigos tiene su sala. El creador invita a otros usuarios por su nombre de usuario y les asigna un rol (*Propietario*, *Editor* o *Lector*); solo propietarios y editores pueden registrar partidas.
- **Registro de partidas** en dos modos:
  - **Rápido**: puntos, plenos y semiplenos de cada jugador.
  - **Detallado**: marcador completo tirada a tirada (`X`, `/`, `-`), con la puntuación acumulada, los plenos y los semiplenos calculados automáticamente.
- **Tops** de la sala, con empates en el mismo puesto:
  - **Puntuación**: `(puntos + 5 por semipleno + 10 por pleno) ÷ partidas jugadas`, para que quien juega menos partidas pero mejores no quede por detrás.
  - **Plenos** y **Semiplenos**: total conseguido en la sala.
  - **Victorias**: partidas ganadas (gana quien más puntos + 5 por semipleno + 10 por pleno hace en la partida; no cuentan las partidas de un solo jugador).
- **Historial** de partidas, con el marcador frame a frame de las registradas en modo detallado.
- **Estadísticas** de la sala, filtrables por periodo (todo, últimas 10, últimas 5, este mes):
  - **Resumen**: récord, rey del pleno, más en forma (las 3 últimas partidas frente a su media), más plenos y semiplenos en una partida, más partidas, mayor mejora de un mes a otro, peor partida y rachas (victorias seguidas y partidas por encima de la media).
  - **Evolución**: gráfica de puntuaciones o de tendencia con cada jugador en su color, «Solo yo», récord y media de la sala marcados, y la clasificación de la partida que se toque; carrera del ranking, victorias acumuladas y media por mes.
  - **Jugadores**: ficha de cada jugador (media, mejor y peor partida, regularidad, tendencia, victorias, distribución de puntuaciones), cara a cara entre dos jugadores, y plenos y semiplenos por partida.
  - **Noches**: calendario de noches de bolos, ganador y clasificación de cada noche, e imagen para compartir el resumen (por ejemplo, en WhatsApp).
- **Logros** al estilo Steam: 45 logros en 7 categorías (constancia, puntuación, plenos y semiplenos, tirada a tirada, competición, social y secretos). Los que cuentan algo tienen niveles bronce, plata y oro. Cada logro muestra cuándo se consiguió, el progreso hacia el siguiente nivel y qué porcentaje de jugadores lo tiene. Los secretos aparecen como «❓» hasta que alguien los consigue. Al conseguir uno aparece un aviso; si lo consigues en una partida que apunta otra persona, lo ves la próxima vez que entres. Se pueden ver los logros de los demás desde su ficha en Estadísticas.
- **Próxima partida**: el propietario o un editor fija el día, la hora y, si quiere, el sitio y una nota. Toda la sala recibe una notificación (también si se cambia la hora o se cancela) y otra 2 horas antes. La partida aparece arriba en la sala con una cuenta atrás y un botón para mandarla al grupo de WhatsApp.
- **Billar**: duelos entre amigos, uno contra uno o por parejas (hasta 4 por equipo). Cualquiera crea un duelo buscando a los jugadores por su nombre de usuario y le aparece a todos los que juegan en él. El marcador cuenta las victorias de cada equipo: en uno contra uno dice «Víctor es el padre de Dani» (o «Empate: aquí nadie es el padre de nadie»), y por equipos quién va ganando y por cuánto. Cualquier jugador del duelo apunta partidas: quién gana (o empate), cómo («Ha metido todas» o «X metió la negra» antes de tiempo) y cuándo fue la batalla, que puede ser hoy, ayer o cualquier día pasado (nunca en el futuro). Hay empate cuando la negra entra antes de tiempo, se saca, y el mismo equipo la vuelve a meter en el momento correcto. Se puede borrar la última partida apuntada.
- **Motes**: en cada partida se puede otorgar un mote a un jugador, que queda guardado en su perfil.
- **Notificaciones push** en el móvil (iPhone y Android) y en el ordenador: partida apuntada con tus puntos y tu puesto, logros, adelantamientos en el top, ganador de la noche, récord de la sala, motes, salas y permisos, próxima partida fijada, cambiada o cancelada, y recordatorio del día de bolos. Cada uno elige en su perfil qué avisos recibe.
- **Estilos**: en el menú del avatar (Perfil, Estilo y Salir) cada uno elige entre 9 estilos, cada uno con su propia distribución: Clásico, Neón, Bola y cristal, Cromos, Pista de madera, Recreativa, Cómic, Minimal con bolos y Hoja de puntuación. El estilo se guarda en la cuenta, así que se ve igual en todos tus móviles. La barra de abajo es Salas · Billar · «+» · Extra · Perfil: el «+» cambia según dónde estés: apunta partida dentro de una sala, crea una sala en Salas, crea un duelo en Billar y apunta una partida dentro de un duelo. La sección en la que estás se marca en la barra. Extra es, de momento, una página de «próximamente».
- **Web instalable**: se puede añadir a la pantalla de inicio y se abre a pantalla completa, como una app.
- **Usuarios**: cada cuenta tiene un usuario (por ejemplo `laura`), que es lo que se ve en todas las pantallas (tops, historial, estadísticas, duelos y avisos), y un nombre, que se ve en su perfil. El usuario no se repite ni distingue mayúsculas (`Laura` y `laura` son el mismo) y tiene de 3 a 30 letras, números, punto, guion o guion bajo. Al tocar un usuario se abre su perfil con su nombre, sus totales, sus motes y sus logros; cualquiera con cuenta puede verlo, pero nunca se muestran el correo ni el teléfono de nadie. Para añadir a alguien a una sala o a un duelo se busca por usuario y salen sugerencias mientras escribes.
- **Perfil** con los totales del jugador y los motes que ha ido ganando.
- **Cuentas de usuario**: registro, inicio de sesión con JWT, contraseñas cifradas con bcrypt y recuperación de contraseña por correo (enlace de un solo uso válido 20 minutos, como mucho uno por minuto). Al cambiar la contraseña se cierran las sesiones abiertas.

## Tecnologías

| Capa | Herramientas |
| --- | --- |
| Backend | Python 3.11, FastAPI, SQLAlchemy, Pydantic |
| Base de datos | SQLite por defecto (cualquier base de datos compatible con SQLAlchemy mediante `DATABASE_URL`) |
| Frontend | Plantillas Jinja2, Tailwind CSS, Alpine.js y Chart.js (cargados por CDN) |
| Autenticación | JWT (`python-jose`) y bcrypt (`passlib`) |
| Tests y despliegue | pytest, GitHub Actions, Docker y Docker Compose |

## Puesta en marcha

### Con Docker

```bash
git clone https://github.com/Elvictor20/bowling-app.git
cd bowling-app
docker compose up --build
```

La aplicación queda disponible en <http://localhost:8000>. La base de datos se guarda en `./data/bowling.db`, fuera del contenedor, así que los datos se conservan entre reinicios.

### En local

```bash
python -m venv venv
source venv/bin/activate        # En Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Configuración

La aplicación se configura con variables de entorno. Con Docker Compose basta con copiar `.env.example` a `.env` y editar los valores; en local hay que exportarlas en la terminal antes de arrancar.

| Variable | Descripción | Valor por defecto |
| --- | --- | --- |
| `SECRET_KEY` | Clave con la que se firman los JWT. **Cámbiala** si vas a exponer la app. | Clave de ejemplo |
| `APP_URL` | Dirección pública de la web, para los enlaces de los correos. | `http://localhost:8000` |
| `DATABASE_URL` | Cadena de conexión de SQLAlchemy. | `sqlite:///./data/bowling.db` |
| `SMTP_HOST` | Servidor de correo. Sin él, el envío está desactivado. | Sin definir |
| `SMTP_SECURITY` | `starttls`, `ssl` o `none` (por ejemplo, un Postfix en la misma máquina). | `starttls` |
| `SMTP_PORT` | Puerto del servidor de correo. | 587, 465 o 25 según `SMTP_SECURITY` |
| `SMTP_USER`, `SMTP_PASSWORD` | Credenciales SMTP. Opcionales si el servidor no pide autenticación. | Sin definir |
| `EMAILS_FROM`, `EMAILS_FROM_NAME` | Dirección y nombre del remitente. | `SMTP_USER`, `Bowling Club App` |
| `APP_TIMEZONE` | Zona horaria de la bolera, para los logros que dependen de la hora y para agrupar las noches. | `Europe/Madrid` |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` | Claves de las notificaciones push (ver más abajo). Sin ellas, desactivadas. | Sin definir |
| `EMAILS_CONSOLE` | `true` para imprimir los correos en la consola en vez de enviarlos (desarrollo). | Sin definir |

Si el envío de correos no está configurado, la web lo dice al pedir un enlace de recuperación en vez de fingir que lo ha mandado. Para desarrollar en local, `EMAILS_CONSOLE=true` imprime los correos (y el enlace) en la consola del servidor. Si el servidor de correo está en la misma máquina que el contenedor de Docker, usa `SMTP_HOST=host.docker.internal`.

## Notificaciones push

Funcionan con **Web Push**, sin app nativa ni cuenta de desarrollador de Apple:

- **Android** (Chrome, Firefox, Edge…) y ordenador: directamente desde el navegador.
- **iPhone/iPad** (iOS 16.4 o posterior): hay que añadir la web a la pantalla de inicio (Compartir → *Añadir a pantalla de inicio*) y activarlas desde la app que aparece. El perfil lo explica paso a paso.

Para activarlas en el servidor:

1. La web tiene que ir por **HTTPS** (los navegadores no permiten notificaciones sin él).
2. Genera las claves una sola vez: `docker compose run --rm web python -m app.push` (o `python -m app.push` en local).
3. Copia las tres líneas que imprime (`VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` y `VAPID_SUBJECT`, con tu correo) en el `.env` y reinicia. Guarda bien las claves: si cambian, cada móvil tiene que volver a activar las notificaciones.
4. Cada usuario entra en su perfil → *Notificaciones* → *Activar* y puede mandarse una notificación de prueba.

El ganador de la noche se anuncia cuando una sala lleva 90 minutos sin partidas nuevas, y el recordatorio sale el día de bolos de la sala (lo pone el propietario debajo del nombre de la sala) 2 horas antes de la quedada. Si ese día hay una partida fijada, el recordatorio usa su hora y su sitio y no se manda dos veces. Una tarea interna lo revisa cada 5 minutos.

## API

Además de las páginas, el backend expone una API REST bajo `/api`. FastAPI genera la documentación interactiva en <http://localhost:8000/docs>.

| Método | Ruta | Descripción |
| --- | --- | --- |
| `POST` | `/api/auth/register` | Crear una cuenta |
| `POST` | `/api/auth/login` | Iniciar sesión y obtener el token |
| `POST` | `/api/auth/forgot-password` | Pedir el enlace de recuperación |
| `POST` | `/api/auth/reset-password` | Establecer una nueva contraseña |
| `GET` | `/api/users/me` | Perfil, totales y motes del usuario |
| `PATCH` | `/api/users/me` | Editar nombre, usuario, correo y teléfono |
| `POST` | `/api/users/me/password-reset` | Enviar al correo un enlace para cambiar la contraseña |
| `GET` | `/api/users/me/achievements` | Logros del usuario (con niveles, progreso y rareza) |
| `GET` | `/api/users/me/achievements/unseen` | Logros nuevos aún no vistos (quedan como vistos) |
| `GET` | `/api/users/{id}` | Perfil público de un jugador: usuario, nombre, totales y motes |
| `GET` | `/api/users/{id}/achievements` | Logros de cualquier jugador |
| `GET` `POST` | `/api/rooms` | Listar mis salas / crear una sala |
| `GET` | `/api/rooms/{id}` | Datos de una sala |
| `GET` `POST` | `/api/rooms/{id}/members` | Listar / añadir miembros |
| `PATCH` | `/api/rooms/{id}/members/{user_id}` | Cambiar el rol de un miembro |
| `GET` `POST` | `/api/rooms/{id}/games` | Historial / registrar una partida |
| `GET` | `/api/rooms/{id}/leaderboard?by=average\|strikes\|spares\|wins` | Tops de la sala |
| `GET` | `/api/rooms/{id}/stats` | Récords y evolución de puntuaciones |
| `GET` | `/api/users/search?q=` | Buscar usuarios por nombre de usuario o nombre (al menos 2 letras) |
| `GET` `POST` | `/api/duels` | Mis duelos de billar / crear un duelo |
| `GET` | `/api/duels/{id}` | Marcador y partidas de un duelo (solo sus jugadores) |
| `POST` | `/api/duels/{id}/games` | Apuntar una partida (ganador, cómo y cuándo; no se admiten fechas futuras) |
| `DELETE` | `/api/duels/{id}/games/last` | Borrar la última partida apuntada |
| `GET` `PUT` | `/api/users/me/theme` | Estilo elegido y lista de estilos (también pone la cookie `bc_theme`) |
| `GET` `PUT` `DELETE` | `/api/rooms/{id}/next-game` | Próxima partida (fijarla, cambiarla o cancelarla: propietario y editores) |
| `GET` `PUT` | `/api/rooms/{id}/reminder` | Día y hora de bolos de la sala (cambiarlo, solo el propietario) |
| `GET` | `/api/push/config` | ¿Están activadas las notificaciones? Clave pública para suscribirse |
| `POST` `DELETE` | `/api/push/subscriptions` | Activar / desactivar las notificaciones en un dispositivo |
| `GET` `PUT` | `/api/push/settings` | Qué avisos recibe el usuario |
| `POST` | `/api/push/test` | Enviarse una notificación de prueba |

## Estilos

Cada estilo tiene su carpeta en `app/templates/themes/<estilo>/` (cabecera, barra de abajo, entrada, salas, sala, perfil, logros, Extra y Billar: lista de duelos y duelo) y su hoja en `app/static/css/themes/<estilo>.css`. Si a un estilo le falta una pantalla, usa la del Clásico. La lógica de cada pantalla es común y está en `app/static/js/pages/`. Las partes compartidas (apuntar partida, crear duelo y apuntar partida de billar, estadísticas, paneles y ajustes del perfil) se adaptan a cada estilo con `app/static/css/skin.css`. Los estilos están en `app/themes.py`; para añadir uno basta con una entrada ahí, su hoja y las pantallas que quieras cambiar.

## Tests

```bash
pytest                          # backend
node --test tests/js/*.test.js  # cálculos de las estadísticas y frases de los duelos de billar
```

Los tests cubren el registro e inicio de sesión, las salas y el ranking, el guardado de partidas detalladas, las estadísticas, los duelos de billar y el flujo de recuperación de contraseña. Se ejecutan automáticamente en cada *push* con GitHub Actions.

## Estructura del proyecto

```
app/
├── main.py          # Aplicación FastAPI y rutas de las páginas
├── auth.py          # Hash de contraseñas y JWT
├── database.py      # Conexión y sesión de SQLAlchemy
├── models.py        # Modelos: usuarios, salas, miembros, partidas, puntuaciones, duelos
├── schemas.py       # Esquemas Pydantic de la API
├── routers/         # Endpoints: auth, users, rooms, billar
├── services/        # Envío de correos
└── templates/       # Páginas (Jinja2 + Alpine.js)
tests/               # Tests de la API
```

## Licencia

Distribuido bajo la licencia [MIT](LICENSE).
