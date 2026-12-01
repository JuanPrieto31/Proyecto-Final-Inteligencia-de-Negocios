"""Configuración del tablero, leída del archivo .env (que NO se sube al repositorio).

Usa las mismas variables que carga.py (PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD)
más SECRET_KEY para firmar la sesión.
"""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv(Path(__file__).parent / ".env")


def _obligatoria(nombre):
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(f"Falta {nombre} en el archivo .env (ver .env.ejemplo)")
    return valor


# Si existe DATABASE_URL se usa tal cual; si no, se arma con las variables PG*.
DATABASE_URL = os.getenv("DATABASE_URL") or URL.create(
    "postgresql+psycopg2",
    username=os.getenv("PGUSER", "postgres"),
    password=os.getenv("PGPASSWORD") or None,
    host=os.getenv("PGHOST", "localhost"),
    port=int(os.getenv("PGPORT", "5432")),
    database=os.getenv("PGDATABASE", "postgres"),
)
SECRET_KEY = _obligatoria("SECRET_KEY")

# Sesión: se cierra sola tras este tiempo sin actividad.
MINUTOS_SESION = int(os.getenv("MINUTOS_SESION", "30"))
DURACION_SESION = timedelta(minutes=MINUTOS_SESION)

# Poner COOKIE_SEGURA=1 cuando el tablero se sirva por HTTPS (servidor del curso).
COOKIE_SEGURA = os.getenv("COOKIE_SEGURA", "0") == "1"

# Bloqueo tras intentos fallidos de inicio de sesión.
MAX_INTENTOS = int(os.getenv("MAX_INTENTOS", "5"))
MINUTOS_BLOQUEO = int(os.getenv("MINUTOS_BLOQUEO", "15"))
