"""Ruta de un trabajador entre su casa y la sede.

- Con OSRM_URL (contenedor OSRM con el mapa de Guatemala de OpenStreetMap, F1): ruta real por calles.
- Sin OSRM_URL: línea recta densificada a 30 km/h. SOLO para desarrollo y pruebas; se marca `aproximada`.
Nunca se usa Google aquí (ver docs/decisiones.md D-02).

F1: `Ruta.duraciones_s` guarda el tiempo libre de cada segmento de `puntos`, para saber a qué hora
llega el trabajador a cada corredor (no a la hora en que sale de casa). `config/rutas_demo.json`
tiene rutas precalculadas de la empresa de la demo para que ésta no dependa de OSRM en vivo.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache

import httpx

from app.config import CONFIG_DIR, OSRM_URL
from app.dominio.geo import Punto, haversine_m

VELOCIDAD_APROX_KMH = 30.0
PASO_DENSIFICADO_M = 50.0


@dataclass(frozen=True)
class Ruta:
    puntos: tuple[Punto, ...]
    distancia_m: float
    duracion_libre_s: float   # tiempo sin congestión
    aproximada: bool
    duraciones_s: tuple[float, ...] = ()   # tiempo libre por segmento de `puntos`; len = len(puntos) - 1

    def offset_libre_s(self, idx: int) -> float:
        """Segundos libres acumulados hasta el punto `idx` de la ruta."""
        if len(self.puntos) < 2:
            return 0.0
        idx = max(0, min(idx, len(self.puntos) - 1))
        if self.duraciones_s:
            return sum(self.duraciones_s[:idx])
        return self.duracion_libre_s * idx / (len(self.puntos) - 1)


def _redondear(p: Punto) -> Punto:
    return (round(p[0], 4), round(p[1], 4))   # ~11 m: permite cachear rutas de vecinos


def _densificar_con_duraciones(puntos: list[Punto], duraciones_s: list[float]
                               ) -> tuple[tuple[Punto, ...], tuple[float, ...]]:
    """Densifica a PASO_DENSIFICADO_M repartiendo la duración de cada segmento entre los nuevos."""
    if len(puntos) < 2:
        return tuple(puntos), ()
    salida_p: list[Punto] = [puntos[0]]
    salida_d: list[float] = []
    for i, (p, q) in enumerate(zip(puntos, puntos[1:])):
        n = max(1, math.ceil(haversine_m(p, q) / PASO_DENSIFICADO_M))
        dur = duraciones_s[i] if i < len(duraciones_s) else 0.0
        for j in range(1, n + 1):
            t = j / n
            salida_p.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
            salida_d.append(dur / n)
    return tuple(salida_p), tuple(salida_d)


def _duraciones_por_distancia(puntos: list[Punto], duracion_total_s: float) -> list[float]:
    """Sin anotaciones de OSRM (o en línea recta): reparte la duración proporcional a la distancia."""
    distancias = [haversine_m(p, q) for p, q in zip(puntos, puntos[1:])]
    total = sum(distancias)
    if total <= 0:
        return [0.0] * len(distancias)
    return [duracion_total_s * d / total for d in distancias]


@lru_cache(maxsize=1)
def _rutas_demo() -> dict[tuple[Punto, Punto], Ruta]:
    """Rutas precalculadas de la demo (config/rutas_demo.json), indexadas por origen/destino redondeados."""
    archivo = CONFIG_DIR / "rutas_demo.json"
    if not archivo.exists():
        return {}
    data = json.loads(archivo.read_text(encoding="utf-8"))
    salida: dict[tuple[Punto, Punto], Ruta] = {}
    for r in data.get("rutas", []):
        origen, destino = _redondear(tuple(r["origen"])), _redondear(tuple(r["destino"]))
        puntos = tuple((float(p[0]), float(p[1])) for p in r["puntos"])
        duraciones = tuple(float(d) for d in r.get("duraciones_s", []))
        salida[(origen, destino)] = Ruta(puntos, float(r["distancia_m"]), float(r["duracion_libre_s"]),
                                         False, duraciones)
    return salida


def _ruta_osrm(origen: Punto, destino: Punto) -> Ruta:
    url = f"{OSRM_URL}/route/v1/driving/{origen[1]},{origen[0]};{destino[1]},{destino[0]}"
    r = httpx.get(url, params={"overview": "full", "geometries": "geojson",
                               "annotations": "duration"}, timeout=10)
    r.raise_for_status()
    ruta = r.json()["routes"][0]
    puntos = [(lat, lon) for lon, lat in ruta["geometry"]["coordinates"]]
    # OSRM devuelve una anotación por segmento de cada tramo (leg); con dos waypoints hay un solo tramo.
    anotadas = [float(d) for leg in ruta.get("legs", []) for d in leg.get("annotation", {}).get("duration", [])]
    if len(anotadas) == len(puntos) - 1:
        duraciones = anotadas
    else:
        duraciones = _duraciones_por_distancia(puntos, float(ruta["duration"]))
    puntos_d, duraciones_d = _densificar_con_duraciones(puntos, duraciones)
    return Ruta(puntos_d, float(ruta["distance"]), float(ruta["duration"]), False, duraciones_d)


@lru_cache(maxsize=20_000)
def _ruta_cacheada(origen: Punto, destino: Punto) -> Ruta:
    demo = _rutas_demo().get((origen, destino))
    if demo is not None:
        return demo
    if OSRM_URL:
        return _ruta_osrm(origen, destino)
    d = haversine_m(origen, destino) * 1.3   # factor de tortuosidad típico
    duracion = d / (VELOCIDAD_APROX_KMH / 3.6)
    puntos, duraciones = _densificar_con_duraciones([origen, destino], [duracion])
    return Ruta(puntos, d, duracion, aproximada=True, duraciones_s=duraciones)


def obtener_ruta(origen: Punto, destino: Punto) -> Ruta:
    return _ruta_cacheada(_redondear(origen), _redondear(destino))


def limpiar_cache() -> None:
    """Pruebas: olvida rutas y el archivo de rutas de demo."""
    _ruta_cacheada.cache_clear()
    _rutas_demo.cache_clear()
