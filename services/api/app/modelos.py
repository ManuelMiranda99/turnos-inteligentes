"""Tablas: usuarios, empresas (sedes) y trabajadores. Sin nombres ni direcciones: solo zona y coordenada aproximada."""

from __future__ import annotations

from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


class Usuario(Base):
    """Cuenta de la plataforma (F8, D-19). Una cuenta = una organización con una o más sedes."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    correo: Mapped[str] = mapped_column(String(254), unique=True, index=True)   # siempre en minúsculas
    hash_contrasena: Mapped[str] = mapped_column(String(100))
    nombre_organizacion: Mapped[str] = mapped_column(String(120))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)

    empresas: Mapped[list[Empresa]] = relationship(back_populates="usuario", cascade="all, delete-orphan")


class Empresa(Base):
    __tablename__ = "empresas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    # F8: dueño (None = empresa pública de la demo, sin dueño). Pública = cualquiera la lee, nadie la modifica
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True, nullable=True
    )
    publica: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa.false())
    creado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=_ahora, nullable=True)

    usuario: Mapped[Usuario | None] = relationship(back_populates="empresas")

    trabajadores: Mapped[list[Trabajador]] = relationship(
        back_populates="empresa", cascade="all, delete-orphan"
    )


class Trabajador(Base):
    __tablename__ = "trabajadores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id", ondelete="CASCADE"), index=True)
    codigo: Mapped[str] = mapped_column(String(40))
    zona: Mapped[str] = mapped_column(String(80))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    salario_mensual: Mapped[float] = mapped_column(Float)
    hora_entrada: Mapped[str] = mapped_column(String(5))          # "HH:MM"
    ventana_inicio: Mapped[str] = mapped_column(String(5))        # igual a hora_entrada si es fija
    ventana_fin: Mapped[str] = mapped_column(String(5))
    puede_teletrabajar: Mapped[bool] = mapped_column(Boolean, default=False)
    dias_teletrabajo_max: Mapped[int] = mapped_column(Integer, default=0)
    dias_teletrabajo_actuales: Mapped[int] = mapped_column(Integer, default=0, server_default="0")   # línea base (F3)
    area: Mapped[str] = mapped_column(String(60), default="General")
    # F8: True si la planilla no traía lat/lon y se puso un punto dentro del radio de la zona
    ubicacion_aproximada: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa.false())

    empresa: Mapped[Empresa] = relationship(back_populates="trabajadores")
