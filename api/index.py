"""Punto de entrada para Vercel: expone el servidor Flask del tablero como `app`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import server as app  # noqa: E402,F401
