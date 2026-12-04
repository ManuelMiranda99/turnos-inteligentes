"""Geometría básica sobre coordenadas (lat, lon) en grados."""

from __future__ import annotations

import math

Punto = tuple[float, float]
R_TIERRA_M = 6_371_000.0


def haversine_m(a: Punto, b: Punto) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * R_TIERRA_M * math.asin(math.sqrt(h))


def longitud_m(linea: list[Punto]) -> float:
    return sum(haversine_m(p, q) for p, q in zip(linea, linea[1:]))


def densificar(linea: list[Punto], paso_m: float = 50.0) -> list[Punto]:
    """Inserta puntos para que ningún segmento mida más de `paso_m`."""
    if len(linea) < 2:
        return list(linea)
    salida: list[Punto] = [linea[0]]
    for p, q in zip(linea, linea[1:]):
        n = max(1, math.ceil(haversine_m(p, q) / paso_m))
        for i in range(1, n + 1):
            t = i / n
            salida.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return salida
