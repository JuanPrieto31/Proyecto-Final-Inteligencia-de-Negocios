"""Conexión a PostgreSQL. La dirección y la contraseña vienen del .env."""
from sqlalchemy import create_engine

import config

engine = create_engine(config.DATABASE_URL, pool_pre_ping=True, future=True)
