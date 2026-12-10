"""Caché de las preguntas de ejemplo (F4, tarea 7): respaldo si OpenRouter falla en la demo.

Las respuestas se generaron desde las herramientas (scripts/generar_evaluacion_agente.py),
con sus cifras y fuentes, para la empresa demo exacta (`condicion`: nombre y planilla). Si la
pregunta coincide y la empresa es esa, `/chat` responde desde la caché — incluso sin llave—;
para cualquier otra empresa o pregunta no aplica, porque las cifras serían de otra planilla.

Desde F8 la demo es la empresa pública que crea la API al arrancar ("Ficticia Trébol (demo)"):
la condición se cumple si la empresa es pública, su nombre empieza con `nombre_empresa` y tiene
esa planilla. Una empresa privada con el mismo nombre no usa la caché (igual que la web, F6).
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path

from sqlalchemy.orm import Session

from app.modelos import Empresa

# En el repo: <raíz>/evaluacion/cache_ejemplos.json. En Docker: /srv/evaluacion/... (ver
# Dockerfile de la API). AGENTE_CACHE_EJEMPLOS permite apuntar a otro archivo.
def _en_raiz(nivel: int) -> Path:
    """`evaluacion/...` bajo el ancestro `nivel` de este archivo (en Docker no hay 4 niveles)."""
    padres = Path(__file__).resolve().parents
    base = padres[nivel] if len(padres) > nivel else Path("/srv")
    return base / "evaluacion" / "cache_ejemplos.json"


_CANDIDATOS = [_en_raiz(4), _en_raiz(2), Path("/srv/evaluacion/cache_ejemplos.json")]


def _normalizar(texto: str) -> str:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", texto.lower())
                         if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", sin_tildes)).strip()


def _cargar() -> list[dict]:
    ruta_env = os.getenv("AGENTE_CACHE_EJEMPLOS", "")
    candidatos = ([Path(ruta_env)] if ruta_env else []) + _CANDIDATOS
    for ruta in candidatos:
        if ruta.exists():
            try:
                datos = json.loads(ruta.read_text(encoding="utf-8"))
                return datos if isinstance(datos, list) else datos.get("ejemplos", [])
            except (ValueError, OSError):
                return []
    return []


def buscar(db: Session, empresa_id: int, mensaje: str) -> dict | None:
    """La respuesta en caché si pregunta y empresa demo coinciden; si no, None."""
    empresa = db.get(Empresa, empresa_id)
    if empresa is None:
        return None
    buscada = _normalizar(mensaje)
    for entrada in _cargar():
        condicion = entrada.get("condicion") or {}
        if not getattr(empresa, "publica", False):
            continue
        if not empresa.nombre.startswith(condicion.get("nombre_empresa") or "\0"):
            continue
        if condicion.get("n_trabajadores") != len(empresa.trabajadores):
            continue
        if _normalizar(entrada.get("pregunta", "")) == buscada:
            return entrada
    return None
