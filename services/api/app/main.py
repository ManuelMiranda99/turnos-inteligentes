"""API de Turnos Inteligentes. Documentación interactiva en /docs."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import crear_tablas
from app.dominio import pronostico
from app.routers import analisis, chat, empresas


@asynccontextmanager
async def lifespan(_: FastAPI):
    crear_tablas()
    yield


app = FastAPI(
    title="Turnos Inteligentes",
    description="Costo del tráfico para una planilla y horarios que lo reducen, con pronósticos propios "
    "de congestión en corredores de la Ciudad de Guatemala.",
    version="0.1.0",
    lifespan=lifespan,
)
app.include_router(empresas.router)
app.include_router(analisis.router)
app.include_router(chat.router)


@app.get("/salud", tags=["sistema"])
def salud():
    disponible = pronostico.disponible()
    return {"estado": "ok", "pronostico_disponible": disponible,
            "fuente_pronostico": pronostico.fuente() if disponible else None}
