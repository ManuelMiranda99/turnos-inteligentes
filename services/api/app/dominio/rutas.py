"""Ruta de un trabajador entre su casa y la sede.

- Con OSRM_URL (contenedor OSRM con el mapa de Guatemala de OpenStreetMap, F1): ruta real por calles.
- Sin OSRM_URL: línea recta densificada a 30 km/h. SOLO para desarrollo y pruebas; se marca `aproximada`.
Nunca se usa Google aquí (ver docs/decisiones.md D-02).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import httpx

from app.config import OSRM_URL
from app.dominio.geo import Punto, densificar, haversine_m

VELOCIDAD_APROX_KMH = 30.0


@dataclass(frozen=True)
class Ruta:
    puntos: tuple[Punto, ...]
    distancia_m: float
    duracion_libre_s: float   # tiempo sin congestión
    aproximada: bool


def _redondear(p: Punto) -> Punto:
    return (round(p[0], 4), round(p[1], 4))   # ~11 m: permite cachear rutas de vecinos


@lru_cache(maxsize=20_000)
def _ruta_cacheada(origen: Punto, destino: Punto) -> Ruta:
    if OSRM_URL:
        url = f"{OSRM_URL}/route/v1/driving/{origen[1]},{origen[0]};{destino[1]},{destino[0]}"
        r = httpx.get(url, params={"overview": "full", "geometries": "geojson"}, timeout=10)
        r.raise_for_status()
        ruta = r.json()["routes"][0]
        puntos = tuple((lat, lon) for lon, lat in ruta["geometry"]["coordinates"])
        return Ruta(densificar(list(puntos), 50.0), ruta["distance"], ruta["duration"], aproximada=False)
    d = haversine_m(origen, destino) * 1.3   # factor de tortuosidad típico
    return Ruta(tuple(densificar([origen, destino], 50.0)), d, d / (VELOCIDAD_APROX_KMH / 3.6), aproximada=True)


def obtener_ruta(origen: Punto, destino: Punto) -> Ruta:
    return _ruta_cacheada(_redondear(origen), _redondear(destino))
