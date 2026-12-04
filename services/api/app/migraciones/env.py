"""Entorno de Alembic (D-25). La URL sale de DATABASE_URL (app/config.py), no de alembic.ini.

`render_as_batch=True` permite ALTER TABLE en SQLite (pruebas y desarrollo sin Docker); en Postgres no cambia nada.
"""

from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine

from app import modelos  # noqa: F401  (registra las tablas en Base.metadata)
from app.config import DATABASE_URL
from app.db import Base

config = context.config
target_metadata = Base.metadata


def _configurar(conexion) -> None:
    context.configure(connection=conexion, target_metadata=target_metadata, render_as_batch=True,
                      compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


conexion = config.attributes.get("connection")
if conexion is not None:          # la API pasa su propia conexión (app/db.py: migrar)
    _configurar(conexion)
else:                             # CLI: uv run alembic upgrade head
    url = config.get_main_option("sqlalchemy.url") or DATABASE_URL
    with create_engine(url).connect() as c:
        _configurar(c)
        c.commit()
