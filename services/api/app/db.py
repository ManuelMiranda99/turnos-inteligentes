"""Conexión a la base de datos. Postgres en docker compose; SQLite para pruebas locales."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_URL

_kwargs = {"connect_args": {"check_same_thread": False}} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, **_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


MIGRACIONES = Path(__file__).resolve().parent / "migraciones"
CLAVE_BLOQUEO_MIGRACION = 250425   # pg_advisory_xact_lock: una sola migración a la vez en Postgres
# Bases creadas con create_all antes de D-25 (sin tabla alembic_version): en qué revisión están
_ADOPTAR = [("trabajadores", "dias_teletrabajo_actuales", "0002"), ("trabajadores", None, "0001")]


def _config_alembic(conexion) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRACIONES))
    cfg.attributes["connection"] = conexion
    return cfg


def _revision_heredada(conexion) -> str | None:
    """Revisión de una base sin historial de Alembic, según sus tablas y columnas. None = base vacía."""
    insp = inspect(conexion)
    if insp.has_table("alembic_version"):
        return None
    for tabla, columna, revision in _ADOPTAR:
        if insp.has_table(tabla) and (columna is None or columna in {c["name"] for c in insp.get_columns(tabla)}):
            return revision
    return None


def migrar(destino: str = "head", motor: Engine | None = None) -> None:
    """Lleva la base a la última migración sin borrar datos (D-25). Lo llama la API al arrancar.

    Una base creada con create_all (antes de D-25) se marca en la revisión que corresponde a sus columnas y
    desde ahí se aplican las migraciones que faltan."""
    with (motor or engine).begin() as conexion:
        if conexion.dialect.name == "postgresql":
            # si arrancan varias réplicas a la vez, migra una y las demás esperan (se suelta al terminar la transacción)
            conexion.execute(text("select pg_advisory_xact_lock(:clave)"), {"clave": CLAVE_BLOQUEO_MIGRACION})
        cfg = _config_alembic(conexion)
        heredada = _revision_heredada(conexion)
        if heredada is not None:
            command.stamp(cfg, heredada)
        command.upgrade(cfg, destino)
