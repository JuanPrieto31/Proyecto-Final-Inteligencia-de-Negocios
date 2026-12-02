"""Conexión a PostgreSQL. La dirección y la contraseña vienen del .env (o de las
variables de entorno de Vercel)."""
import os

from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

import config

# En Vercel cada petición puede correr en una instancia distinta: no se guardan
# conexiones abiertas (el pooler de Supabase se encarga de reutilizarlas).
_opciones = {"poolclass": NullPool} if os.getenv("VERCEL") else {"pool_pre_ping": True}
engine = create_engine(config.DATABASE_URL, future=True, **_opciones)
