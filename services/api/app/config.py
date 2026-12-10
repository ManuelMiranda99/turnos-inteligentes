"""Configuración leída de variables de entorno (ver .env.example)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

# En el repo: services/api/app/config.py → raíz = parents[3]. En Docker (/srv/app) no existe;
# ahí CONFIG_DIR y DATA_DIR vienen del Dockerfile.
_P = Path(__file__).resolve().parents
_REPO = _P[3] if len(_P) > 3 else _P[-1]

CONFIG_DIR = Path(os.getenv("CONFIG_DIR", _REPO / "config"))
DATA_DIR = Path(os.getenv("DATA_DIR", _REPO / "data"))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./turnos_local.db")
OSRM_URL = os.getenv("OSRM_URL", "")  # vacío = ruta aproximada en línea recta (solo desarrollo)
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "")
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "")
JWT_SECRET = os.getenv("JWT_SECRET", "")   # F8: firma de las sesiones; sin ella la API no arranca


@lru_cache
def cargar_yaml(nombre: str) -> dict:
    return yaml.safe_load((CONFIG_DIR / nombre).read_text(encoding="utf-8"))
