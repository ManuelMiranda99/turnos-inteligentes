"""Tablas: empresas (sedes) y trabajadores. Sin nombres ni direcciones: solo zona y coordenada aproximada."""

from __future__ import annotations

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Empresa(Base):
    __tablename__ = "empresas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)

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

    empresa: Mapped[Empresa] = relationship(back_populates="trabajadores")
