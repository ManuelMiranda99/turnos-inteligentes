"""Retraso esperado por corredor-sentido, día de la semana y franja de 10 minutos.

Fuente actual (esqueleto): `data/agregados/perfil_retraso.parquet`, el PERFIL HISTÓRICO agregado del
proyecto de tráfico (media y percentiles por franja). Solo datos agregados: nunca respuestas de Google.
En F2 se reemplaza por los pronósticos del modelo campeón (`pronostico_modelo.parquet`) con las mismas
columnas, y `fuente()` lo reporta.

Columnas: route_id, dow (0=lunes), minuto (minutos desde medianoche, múltiplo de 10),
          retraso_s, p25_s, p75_s, n
"""

from __future__ import annotations

from functools import lru_cache

import pandas as pd

from pathlib import Path

from app.config import DATA_DIR

SEMILLA_DIR = Path(__file__).resolve().parents[2] / "seed"   # copia versionada (D-15)

ARCHIVOS = [("pronostico_modelo.parquet", "modelo"), ("perfil_retraso.parquet", "perfil_historico")]
PRIMER_MIN, ULTIMO_MIN = 5 * 60, 20 * 60 + 50   # ventana de recolección 05:00-20:50


class PronosticoNoDisponible(RuntimeError):
    pass


@lru_cache
def _cargar() -> tuple[dict[tuple[str, int, int], tuple[float, float, float]], str]:
    candidatos = [(DATA_DIR / "agregados" / n, f) for n, f in ARCHIVOS]
    candidatos += [(SEMILLA_DIR / n, f + " (copia del repo)") for n, f in ARCHIVOS]
    for ruta, fuente in candidatos:
        if ruta.exists():
            df = pd.read_parquet(ruta)
            tabla = {
                (r.route_id, int(r.dow), int(r.minuto)): (float(r.retraso_s), float(r.p25_s), float(r.p75_s))
                for r in df.itertuples()
            }
            return tabla, fuente
    raise PronosticoNoDisponible(
        "No hay data/agregados/perfil_retraso.parquet. Generarlo con scripts/exportar_agregados.py (ver README)."
    )


def fuente() -> str:
    return _cargar()[1]


def retraso(route_id: str, dow: int, minuto: float) -> tuple[float, float, float] | None:
    """(retraso_s, p25_s, p75_s) en la franja de 10 min que contiene `minuto`; None fuera de 05:00-20:50."""
    if dow > 4 or not PRIMER_MIN <= minuto <= ULTIMO_MIN + 9:
        return None
    franja = int(minuto // 10 * 10)
    return _cargar()[0].get((route_id, dow, franja))


def disponible() -> bool:
    try:
        _cargar()
        return True
    except PronosticoNoDisponible:
        return False
