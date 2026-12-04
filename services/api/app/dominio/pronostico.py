"""Retraso esperado por corredor-sentido, día de la semana y franja de 10 minutos.

Fuente, en orden de prioridad: `data/agregados/pronostico_modelo.parquet` (el campeón de F2, D-22),
`data/agregados/perfil_retraso.parquet` (perfil histórico) y sus copias en `seed/` (D-15). Solo datos
agregados: nunca respuestas de Google.

Recarga (F5): cada `PRONOSTICO_RECARGA_S` segundos (5 por defecto) se revisa si el archivo que toca usar
cambió (otro archivo, `mtime` o tamaño) y se vuelve a leer, sin reiniciar la API. Así toma el modelo que
publica el DAG de Airflow. Si la lectura falla (p. ej. un archivo a medio escribir) se sigue con el anterior.

Columnas: route_id, dow (0=lunes), minuto (minutos desde medianoche, múltiplo de 10),
          retraso_s, p25_s, p75_s, n
"""

from __future__ import annotations

import hashlib
import io
import os
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from app.config import DATA_DIR

SEMILLA_DIR = Path(__file__).resolve().parents[2] / "seed"   # copia versionada (D-15)

ARCHIVOS = [("pronostico_modelo.parquet", "modelo"), ("perfil_retraso.parquet", "perfil_historico")]
PRIMER_MIN, ULTIMO_MIN = 5 * 60, 20 * 60 + 50   # ventana de recolección 05:00-20:50


RECARGA_S = float(os.getenv("PRONOSTICO_RECARGA_S", "5"))

Tabla = dict[tuple[str, int, int], tuple[float, float, float]]
_fija: tuple[Tabla, str] | None = None    # perfil puesto con `usando()` (evaluación fuera de la API)


@dataclass(frozen=True)
class Cargado:
    tabla: Tabla
    fuente: str
    firma: tuple[str, int, int]           # (ruta, mtime_ns, tamaño): si cambia, se recarga
    version: str                          # hash corto del contenido del archivo
    cargado_en: datetime


_actual: Cargado | None = None
_revisado_en = float("-inf")
_candado = threading.Lock()


class PronosticoNoDisponible(RuntimeError):
    pass


def tabla_desde_df(df: pd.DataFrame) -> Tabla:
    return {
        (r.route_id, int(r.dow), int(r.minuto)): (float(r.retraso_s), float(r.p25_s), float(r.p75_s))
        for r in df.itertuples()
    }


def _candidato() -> tuple[Path, str] | None:
    candidatos = [(DATA_DIR / "agregados" / n, f) for n, f in ARCHIVOS]
    candidatos += [(SEMILLA_DIR / n, f + " (copia del repo)") for n, f in ARCHIVOS]
    return next(((r, f) for r, f in candidatos if r.exists()), None)


def _leer(ruta: Path, fuente: str, firma: tuple[str, int, int]) -> Cargado:
    contenido = ruta.read_bytes()
    tabla = tabla_desde_df(pd.read_parquet(io.BytesIO(contenido)))
    return Cargado(tabla, fuente, firma, hashlib.sha256(contenido).hexdigest()[:12],
                   datetime.now(timezone.utc))


def _cargar() -> Cargado:
    """El pronóstico vigente; revisa el archivo como mucho cada RECARGA_S segundos."""
    global _actual, _revisado_en
    if _actual is not None and time.monotonic() - _revisado_en < RECARGA_S:
        return _actual
    with _candado:
        _revisado_en = time.monotonic()
        cand = _candidato()
        if cand is None:
            if _actual is not None:
                return _actual
            raise PronosticoNoDisponible(
                "No hay data/agregados/perfil_retraso.parquet. Generarlo con scripts/exportar_agregados.py "
                "(ver README).")
        ruta, fuente = cand
        try:
            st = ruta.stat()
            firma = (str(ruta), st.st_mtime_ns, st.st_size)
            if _actual is None or firma != _actual.firma:
                _actual = _leer(ruta, fuente, firma)
        except Exception:
            if _actual is None:
                raise
            _revisado_en = float("-inf")   # archivo a medio escribir: seguir con el anterior y reintentar
        return _actual


def recargar() -> None:
    """Olvida lo cargado; la próxima consulta vuelve a leer el archivo (pruebas)."""
    global _actual, _revisado_en
    with _candado:
        _actual, _revisado_en = None, float("-inf")


def _datos() -> tuple[Tabla, str]:
    if _fija is not None:
        return _fija
    c = _cargar()
    return c.tabla, c.fuente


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


def estado() -> dict:
    """Para /salud: qué archivo se usa, cuándo se cargó y su versión (hash corto)."""
    if _fija is not None:
        return {"fuente_pronostico": _fija[1], "cargado_en": None, "version": None}
    c = _cargar()
    return {"fuente_pronostico": c.fuente, "cargado_en": c.cargado_en.isoformat(timespec="seconds"),
            "version": c.version}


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
