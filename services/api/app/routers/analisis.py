from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import esquemas as E
from app import servicio
from app.db import get_session
from app.dominio import pronostico
from app.dominio.cobertura import corredores
from app.dominio.tiempo import a_min
from app.modelos import Usuario
from app.seguridad import usuario_opcional

router = APIRouter(tags=["análisis"])


@router.get("/empresas/{empresa_id}/diagnostico", response_model=E.Diagnostico)
def diagnostico(empresa_id: int, usuario: Usuario | None = Depends(usuario_opcional),
                db: Session = Depends(get_session)):
    """Horas perdidas y costo mensual por trabajador con su horario actual."""
    servicio.empresa_visible(db, empresa_id, usuario)
    return servicio.diagnostico(db, empresa_id)


@router.post("/empresas/{empresa_id}/optimizar", response_model=E.Comparacion)
def optimizar(empresa_id: int, datos: E.OptimizarIn, usuario: Usuario | None = Depends(usuario_opcional),
              db: Session = Depends(get_session)):
    """Propone una hora de entrada por trabajador (dentro de su ventana) que minimiza el costo."""
    servicio.empresa_visible(db, empresa_id, usuario)
    return servicio.optimizar_empresa(db, empresa_id, datos)


@router.post("/empresas/{empresa_id}/escenarios", response_model=E.Comparacion)
def escenario(empresa_id: int, datos: E.EscenarioIn, usuario: Usuario | None = Depends(usuario_opcional),
              db: Session = Depends(get_session)):
    """"¿Qué pasa si…?": aplica cambios por zona o área y compara contra la situación actual."""
    servicio.empresa_visible(db, empresa_id, usuario)
    return servicio.escenario(db, empresa_id, datos)


@router.get("/escenarios-predefinidos", response_model=list[E.EscenarioPredefinido])
def escenarios_predefinidos():
    """Escenarios con nombre (config/escenarios_demo.yaml) que la UI y el agente pueden aplicar."""
    return servicio.escenarios_predefinidos()


@router.post("/empresas/{empresa_id}/escenarios/{nombre}", response_model=E.Comparacion)
def escenario_predefinido(empresa_id: int, nombre: str, usuario: Usuario | None = Depends(usuario_opcional),
                          db: Session = Depends(get_session)):
    """Aplica un escenario predefinido por su `nombre` y lo compara contra la situación actual."""
    servicio.empresa_visible(db, empresa_id, usuario)
    return servicio.escenario_predefinido(db, empresa_id, nombre)


@router.get("/corredores")
def listar_corredores():
    return [{"id": c.id, "nombre": c.nombre, "puntos": c.puntos[::5].round(5).tolist()} for c in corredores()]


@router.get("/pronostico")
def consultar_pronostico(route_id: str, dow: int, hora: str):
    """Retraso esperado (segundos) en un corredor-sentido, día (0=lunes) y hora."""
    if not pronostico.disponible():
        raise HTTPException(503, "Pronóstico no disponible (ver README).")
    try:
        minuto = a_min(hora)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    r = pronostico.retraso(route_id, dow, minuto)
    if r is None:
        raise HTTPException(404, "Sin dato para esa combinación (solo lun-vie 05:00-20:50).")
    return {"route_id": route_id, "dow": dow, "hora": hora, "retraso_s": r[0], "p25_s": r[1], "p75_s": r[2],
            "fuente": pronostico.fuente()}
