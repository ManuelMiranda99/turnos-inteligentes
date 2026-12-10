"""API de Turnos Inteligentes. Documentación interactiva en /docs."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import servicio
from app.db import SessionLocal, migrar
from app.dominio import pronostico
from app.routers import analisis, auth, chat, empresas
from app.seguridad import exigir_secreto


@asynccontextmanager
async def lifespan(_: FastAPI):
    exigir_secreto()                       # F8: sin JWT_SECRET no arranca (y dice cómo generarlo)
    migrar()
    with SessionLocal() as db:
        servicio.asegurar_empresa_demo(db)  # F8: empresa demo pública, legible sin cuenta
    yield


app = FastAPI(
    title="Turnos Inteligentes",
    description="Costo del tráfico para una planilla y horarios que lo reducen, con pronósticos propios "
    "de congestión en corredores de la Ciudad de Guatemala.",
    version="0.1.0",
    lifespan=lifespan,
)
app.include_router(auth.router)
app.include_router(empresas.router)
app.include_router(empresas.router_planilla)
app.include_router(analisis.router)
app.include_router(chat.router)


@app.get("/salud", tags=["sistema"])
def salud():
    # `fuente_pronostico`, `cargado_en` y `version` (hash corto del archivo) cambian cuando la API
    # recarga un modelo nuevo sin reiniciarse (F5). Sin docstring: cambiaría el contrato congelado.
    disponible = pronostico.disponible()
    info = pronostico.estado() if disponible else {"fuente_pronostico": None, "cargado_en": None, "version": None}
    return {"estado": "ok", "pronostico_disponible": disponible, **info}
