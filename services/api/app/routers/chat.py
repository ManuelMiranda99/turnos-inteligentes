from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import esquemas as E

router = APIRouter(tags=["agente"])


@router.post("/chat")
def chat(datos: E.ChatIn):
    """Agente con herramientas (diagnóstico, optimizar, escenarios) vía OpenRouter. Se implementa en F4."""
    raise HTTPException(501, "Agente pendiente (docs/PLAN.md, fase F4).")
