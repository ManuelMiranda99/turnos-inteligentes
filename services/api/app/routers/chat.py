"""Agente en `/chat` (F4): primero la caché de ejemplos, después el LLM por OpenRouter.

Sin `OPENROUTER_API_KEY` responde 503 con un mensaje claro para cualquier pregunta que no
esté en la caché de ejemplos (tarea 7); el resto del sistema sigue funcionando.
"""

from __future__ import annotations

import time

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app import config as cfg
from app import esquemas as E
from app.agente import agente, cache_ejemplos
from app.db import get_session
from app import herramientas as H
from app.herramientas import usuario_id_desde_token

router = APIRouter(tags=["agente"])


@router.post("/chat", response_model=E.ChatOut)
def chat(datos: E.ChatIn, request: Request, db: Session = Depends(get_session)):
    """Convierte la política de RRHH en restricciones, corre herramientas y redacta sin inventar cifras."""
    inicio = time.perf_counter()
    auth = request.headers.get("authorization", "")
    token = auth.split(" ", 1)[1].strip() if auth.lower().startswith("bearer ") else None
    usuario_id = usuario_id_desde_token(token)
    if token and usuario_id is None:
        raise HTTPException(401, "Sesión inválida o vencida", headers={"WWW-Authenticate": "Bearer"})
    try:                     # D-19: empresa ajena o inexistente → 404 antes de gastar una llamada al LLM
        H.exigir_visible(db, datos.empresa_id, usuario_id)
    except ValueError as err:
        raise HTTPException(404, f"No existe la empresa {datos.empresa_id}") from err
    en_cache = cache_ejemplos.buscar(db, datos.empresa_id, datos.mensaje)
    if en_cache is not None:
        return E.ChatOut(
            respuesta=en_cache["respuesta"],
            restricciones_interpretadas=en_cache.get("restricciones_interpretadas", ""),
            cifras=[E.Cifra(**c) for c in en_cache.get("cifras", [])],
            verificada=bool(en_cache.get("verificada", True)),
            modelo="cache-ejemplos (sin LLM)",
            latencia_ms=round((time.perf_counter() - inicio) * 1000, 1),
            costo_usd=0.0,
            herramientas_usadas=list(en_cache.get("herramientas_usadas", [])),
        )
    if not cfg.OPENROUTER_API_KEY:
        raise HTTPException(503, "Falta OPENROUTER_API_KEY para el agente: define tu propia llave "
                                 "de OpenRouter (ver .env.example). El resto del sistema sigue.")
    try:
        return agente.responder(db, datos, usuario_id)
    except httpx.HTTPStatusError as err:
        raise HTTPException(502, f"OpenRouter rechazó la consulta (HTTP {err.response.status_code}): "
                                 "revisa la llave, el modelo OPENROUTER_MODEL y tu crédito.") from err
    except httpx.HTTPError as err:
        raise HTTPException(502, "No se pudo contactar a OpenRouter (red o timeout); "
                                 "el resto del sistema sigue.") from err
    except RuntimeError as err:
        raise HTTPException(503, str(err)) from err
