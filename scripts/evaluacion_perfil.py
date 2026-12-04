"""Piezas comunes para evaluar estimadores del perfil fuera de muestra (F2, tareas 3 y 4).

- Perfil "real" de prueba: `perfil_prueba_60min.parquet` (franjas de 60 min) expandido a franjas de 10 min,
  para que cada viaje use el retraso de la hora en que cae.
- Empresa demo: sede de `config/empresas_prueba.yaml` + trabajadores sintéticos de `generador` (semilla).
  Se evalúa con el mismo dominio que usa la API (`diagnostico.evaluar`, `optimizador.optimizar`).
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
AGREGADOS = RAIZ / "data" / "agregados"
sys.path.insert(0, str(RAIZ / "services" / "api"))
os.environ.setdefault("CONFIG_DIR", str(RAIZ / "config"))
os.environ.setdefault("DATA_DIR", str(RAIZ / "data"))

from app.config import OSRM_URL, cargar_yaml  # noqa: E402
from app.dominio import pronostico  # noqa: E402
from app.dominio.costo import ParametrosCosto  # noqa: E402
from app.dominio.diagnostico import evaluar, preparar_viaje  # noqa: E402
from app.dominio.generador import generar_trabajadores  # noqa: E402
from app.dominio.optimizador import TrabajadorOpt  # noqa: E402

VALORES = ["retraso_s", "p25_s", "p75_s"]
SEDE_DEMO = "Ficticia Zona 10"
N_DEMO = 100
SEMILLA_DEMO = 42                       # la misma que usa por defecto /empresas/{id}/datos-prueba
RUTAS = "osrm" if OSRM_URL else "linea_recta"


def cargar_corte() -> tuple[pd.DataFrame, pd.DataFrame]:
    return (pd.read_parquet(AGREGADOS / "perfil_entrenamiento.parquet"),
            pd.read_parquet(AGREGADOS / "perfil_prueba_60min.parquet"))


def a_10min(prueba_60: pd.DataFrame) -> pd.DataFrame:
    """Cada franja de 60 min se repite en sus 6 franjas de 10 min."""
    partes = [prueba_60.assign(minuto=prueba_60.minuto + d) for d in range(0, 60, 10)]
    return pd.concat(partes, ignore_index=True)


def a_hora(modelo: pd.DataFrame) -> pd.DataFrame:
    """Promedia las franjas de 10 min a la hora, ponderando por n (como pide F2)."""
    m = modelo.assign(hora=modelo.minuto // 60 * 60, w=modelo.n.clip(lower=1))
    agg = m.groupby(["route_id", "dow", "hora"]).apply(
        lambda g: pd.Series({c: np.average(g[c], weights=g.w) for c in VALORES}), include_groups=False)
    return agg.reset_index().rename(columns={"hora": "minuto"})


def _cdf_aprox(x, p25, p75):
    """CDF aproximada de una celda de prueba a partir de su p25 y p75 (lineal; colas de ancho IQR)."""
    iqr = np.maximum(p75 - p25, 1.0)
    return np.interp(x, [p25 - iqr, p25, p75, p75 + iqr], [0, 0.25, 0.75, 1])


def metricas_celdas(modelo: pd.DataFrame, prueba_60: pd.DataFrame,
                    comunes: set[tuple] | None = None) -> dict[str, float]:
    """MAE/RMSE por franja horaria y cobertura del intervalo [p25, p75] contra la semana de prueba."""
    pred = a_hora(modelo)
    m = prueba_60.merge(pred, on=["route_id", "dow", "minuto"], how="left", suffixes=("_real", ""))
    con = m.dropna(subset=["retraso_s"])
    err = con.retraso_s - con.retraso_s_real
    res = {
        "celdas_con_prediccion": len(con) / len(m),
        "mae_s": float(err.abs().mean()),
        "rmse_s": float(np.sqrt((err ** 2).mean())),
        "sesgo_s": float(err.mean()),
        "media_en_intervalo": float(((con.retraso_s_real >= con.p25_s) & (con.retraso_s_real <= con.p75_s)).mean()),
    }
    cobertura = (np.vectorize(_cdf_aprox)(con.p75_s, con.p25_s_real, con.p75_s_real)
                 - np.vectorize(_cdf_aprox)(con.p25_s, con.p25_s_real, con.p75_s_real))
    res["cobertura_intervalo"] = float(np.average(cobertura, weights=con.n))
    if comunes is not None:
        claves = list(zip(con.route_id, con.dow, con.minuto))
        sel = np.array([k in comunes for k in claves])
        res["mae_comun_s"] = float(err[sel].abs().mean())
    return res


@dataclass
class Empresa:
    nombre: str
    trabajadores: list[TrabajadorOpt]


def empresa(sede: str = SEDE_DEMO, n: int = N_DEMO, semilla: int = SEMILLA_DEMO) -> Empresa:
    s = next(e for e in cargar_yaml("empresas_prueba.yaml")["empresas"] if e["nombre"] == sede)
    filas = generar_trabajadores(n, semilla)
    ts = [TrabajadorOpt(i, t["area"], t["salario_mensual"], t["hora_entrada"],
                        (t["ventana_inicio"], t["ventana_fin"]), 0,
                        preparar_viaje((t["lat"], t["lon"]), (s["lat"], s["lon"])))
          for i, t in enumerate(filas)]
    return Empresa(sede, ts)


def sedes() -> list[str]:
    return [e["nombre"] for e in cargar_yaml("empresas_prueba.yaml")["empresas"]]


def costo(emp: Empresa, perfil: pd.DataFrame, horarios: dict[int, str] | None = None,
          dias: set[int] | None = None) -> tuple[float, float]:
    """(horas_mes, costo_mes_q) de la empresa con el perfil dado; `dias` restringe los días evaluados."""
    if dias is not None:
        perfil = perfil[perfil.dow.isin(dias)]
    p = ParametrosCosto.desde_config()
    horas = q = 0.0
    with pronostico.usando(perfil):
        for t in emp.trabajadores:
            r = evaluar(t.viaje, t.salario, (horarios or {}).get(t.id, t.hora_actual), t.dias_tele, p)
            horas += r.horas_mes or 0
            q += r.costo_mes_q or 0
    return horas, q
