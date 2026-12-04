"""Conexión a la base de datos. Postgres en docker compose; SQLite para pruebas locales."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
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


def crear_tablas() -> None:
    # Decisión del esqueleto: create_all al arrancar (sin migraciones). Ver docs/decisiones.md D-06.
    from app import modelos  # noqa: F401

    Base.metadata.create_all(engine)
