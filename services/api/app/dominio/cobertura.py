"""¿Qué corredores medidos recorre una ruta, en qué sentido y qué fracción de cada uno?

Para cada corredor (geometría de entrada) se busca, para cada uno de sus puntos, el punto más
cercano de la ruta. Un punto del corredor está "cubierto" si la ruta pasa a menos de `umbral_m`.
- fraccion = puntos cubiertos / puntos del corredor (supone retraso uniforme a lo largo del tramo).
- sentido  = "entrada" si la ruta recorre los puntos cubiertos en el mismo orden que el corredor;
             "salida" si los recorre al revés.
- idx_inicio = índice del primer punto de la ruta que cae en el corredor.
- offset_libre_s = tiempo libre acumulado hasta ese punto (F1): la hora a la que el trabajador
  llega al corredor, no la hora en que sale de casa.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from app.config import CONFIG_DIR, cargar_yaml
from app.dominio.geo import Punto, densificar, haversine_m
from app.dominio.rutas import VELOCIDAD_APROX_KMH, Ruta

UMBRAL_M = 120.0
FRACCION_MINIMA = 0.15   # menos que esto se considera que solo cruza el corredor


@dataclass(frozen=True)
class Corredor:
    id: str
    nombre: str
    puntos: np.ndarray     # (n, 2) lat, lon en sentido "entrada"


@dataclass(frozen=True)
class Tramo:
    route_id: str          # p. ej. "c1_roosevelt_entrada"
    fraccion: float
    idx_inicio: int = 0    # primer punto de la ruta dentro del corredor
    offset_libre_s: float = 0.0   # tiempo libre hasta ese punto


@lru_cache
def corredores() -> tuple[Corredor, ...]:
    geom = CONFIG_DIR / "corredores_geometria.json"
    if geom.exists():   # generado en F1 con OSRM a partir de las semillas
        data = json.loads(geom.read_text())
        return tuple(
            Corredor(c["id"], c["nombre"], np.array(densificar([tuple(p) for p in c["puntos"]], 100.0)))
            for c in data["corredores"]
        )
    salida = []
    for c in cargar_yaml("corredores_semillas.yaml")["corredores"]:
        linea: list[Punto] = [tuple(c["origen"]), *[tuple(v) for v in c.get("via", [])], tuple(c["destino"])]
        salida.append(Corredor(c["id"], c["nombre"], np.array(densificar(linea, 100.0))))
    return tuple(salida)


def _distancias_m(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Matriz de distancias aproximada (equirectangular; suficiente a escala de ciudad)."""
    lat0 = np.radians(a[:, 0].mean())
    ay, ax = np.radians(a[:, 0]) * 6_371_000, np.radians(a[:, 1]) * 6_371_000 * np.cos(lat0)
    by, bx = np.radians(b[:, 0]) * 6_371_000, np.radians(b[:, 1]) * 6_371_000 * np.cos(lat0)
    return np.hypot(ay[:, None] - by[None, :], ax[:, None] - bx[None, :])


def _offset_libre_s(ruta: Ruta | list[Punto] | tuple[Punto, ...], idx: int) -> float:
    if isinstance(ruta, Ruta):
        return ruta.offset_libre_s(idx)
    # Lista de puntos (pruebas): estima el tiempo libre a 30 km/h sobre los segmentos recorridos.
    puntos = list(ruta)[:max(0, idx) + 1]
    return sum(haversine_m(p, q) for p, q in zip(puntos, puntos[1:])) / (VELOCIDAD_APROX_KMH / 3.6)


def _sentido(idx_corredor: np.ndarray, idx_ruta: np.ndarray) -> str:
    """Pendiente de la posición en la ruta al avanzar por el corredor: positiva = entrada."""
    if len(idx_ruta) < 2 or np.ptp(idx_corredor) == 0:
        return "entrada"
    return "entrada" if np.polyfit(idx_corredor, idx_ruta, 1)[0] >= 0 else "salida"


def tramos_en_ruta(ruta: Ruta | list[Punto] | tuple[Punto, ...], umbral_m: float = UMBRAL_M) -> list[Tramo]:
    puntos = ruta.puntos if isinstance(ruta, Ruta) else ruta
    r = np.asarray(puntos, dtype=float)
    tramos: list[Tramo] = []
    for c in corredores():
        d = _distancias_m(c.puntos, r)                 # (puntos corredor, puntos ruta)
        cerca = d.min(axis=1) < umbral_m
        fraccion = float(cerca.mean())
        if fraccion < FRACCION_MINIMA:
            continue
        idx_ruta = d.argmin(axis=1)[cerca]             # posición en la ruta de cada punto cubierto
        idx_corredor = np.flatnonzero(cerca)
        idx_inicio = int(idx_ruta.min())
        sentido = _sentido(idx_corredor, idx_ruta)
        tramos.append(Tramo(f"{c.id}_{sentido}", round(fraccion, 3), idx_inicio, _offset_libre_s(ruta, idx_inicio)))
    return tramos
