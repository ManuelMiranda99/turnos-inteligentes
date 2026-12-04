"""Retraso esperado por corredor-sentido, día de la semana y franja de 10 minutos.

Fuente actual (esqueleto): `data/agregados/perfil_retraso.parquet`, el PERFIL HISTÓRICO agregado del
proyecto de tráfico (media y percentiles por franja). Solo datos agregados: nunca respuestas de Google.
En F2 se reemplaza por los pronósticos del modelo campeón (`pronostico_modelo.parquet`) con las mismas
columnas, y `fuente()` lo reporta.

Columnas: route_id, dow (0=lunes), minuto (minutos desde medianoche, múltiplo de 10),
          retraso_s, p25_s, p75_s, n
"""

from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

import pandas as pd

from app.config import DATA_DIR

SEMILLA_DIR = Path(__file__).resolve().parents[2] / "seed"   # copia versionada (D-15)

ARCHIVOS = [("pronostico_modelo.parquet", "modelo"), ("perfil_retraso.parquet", "perfil_historico")]
PRIMER_MIN, ULTIMO_MIN = 5 * 60, 20 * 60 + 50   # ventana de recolección 05:00-20:50


Tabla = dict[tuple[str, int, int], tuple[float, float, float]]
_fija: tuple[Tabla, str] | None = None    # perfil puesto con `usando()` (evaluación fuera de la API)


class PronosticoNoDisponible(RuntimeError):
    pass


def tabla_desde_df(df: pd.DataFrame) -> Tabla:
    return {
        (r.route_id, int(r.dow), int(r.minuto)): (float(r.retraso_s), float(r.p25_s), float(r.p75_s))
        for r in df.itertuples()
    }


@lru_cache
def _cargar() -> tuple[Tabla, str]:
    candidatos = [(DATA_DIR / "agregados" / n, f) for n, f in ARCHIVOS]
    candidatos += [(SEMILLA_DIR / n, f + " (copia del repo)") for n, f in ARCHIVOS]
    for ruta, fuente in candidatos:
        if ruta.exists():
            return tabla_desde_df(pd.read_parquet(ruta)), fuente
    raise PronosticoNoDisponible(
        "No hay data/agregados/perfil_retraso.parquet. Generarlo con scripts/exportar_agregados.py (ver README)."
    )


def _datos() -> tuple[Tabla, str]:
    return _fija if _fija is not None else _cargar()


@contextmanager
def usando(df: pd.DataFrame, fuente: str = "experimento"):
    """Evalúa con otro perfil (mismas columnas) sin tocar los archivos. Lo usan los scripts de F2."""
    global _fija
    anterior, _fija = _fija, (tabla_desde_df(df), fuente)
    try:
        yield
    finally:
        _fija = anterior


def fuente() -> str:
    return _datos()[1]


def retraso(route_id: str, dow: int, minuto: float) -> tuple[float, float, float] | None:
    """(retraso_s, p25_s, p75_s) en la franja de 10 min que contiene `minuto`; None fuera de 05:00-20:50."""
    if dow > 4 or not PRIMER_MIN <= minuto <= ULTIMO_MIN + 9:
        return None
    franja = int(minuto // 10 * 10)
    return _datos()[0].get((route_id, dow, franja))


def disponible() -> bool:
    try:
        _datos()
        return True
    except PronosticoNoDisponible:
        return False
