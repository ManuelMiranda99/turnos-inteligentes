"""Ahorro fuera de muestra (F2, tarea 4): ¿el ahorro que promete el optimizador es real o es ruido?

1. Entrena el estimador solo con `perfil_entrenamiento.parquet`.
2. Optimiza la empresa demo con ese perfil (`optimizador.optimizar`, sin teletrabajo: solo horarios).
3. Mide el ahorro de esos mismos horarios con la semana de prueba (`perfil_prueba_60min.parquet`).
4. Compara ahorro prometido (dentro de muestra) vs. realizado (fuera de muestra), en horas y en Q,
   sobre los mismos días de la semana que trae la prueba.
5. Repite con 20 semillas de trabajadores y con varios umbrales de cambio (D-16; desde F3 en minutos al mes
   por persona, `ahorro_minimo_min`, y el optimizador minimiza horas por D-20).
Registra en MLflow, experimento `ahorro_fuera_de_muestra` (si hay MLFLOW_TRACKING_URI).

    cd services/api
    MLFLOW_TRACKING_URI=http://localhost:5000 uv run --with mlflow-skinny==2.22.* python ../../scripts/ahorro_fuera_muestra.py
"""

from __future__ import annotations

import argparse
import os

import pandas as pd

import evaluacion_perfil as ev
from app.dominio import pronostico
from app.dominio.costo import ParametrosCosto
from app.dominio.optimizador import optimizar
from modelos_perfil import entrenar

EXPERIMENTO = "ahorro_fuera_de_muestra"
SEMILLAS = list(range(1, 21))   # 20 plantillas: con 5 la conclusión dependía de cuáles
UMBRALES_MIN = [5.0, 15.0, 30.0, 60.0, 120.0]   # ahorro_minimo_min (D-16, F3); 30 es el valor por defecto de la API (F3)


def correr(estimador: str, params: dict, paso_min: int) -> pd.DataFrame:
    ent, pru = ev.cargar_corte()
    modelo = entrenar(ent, estimador, **params)
    real = ev.a_10min(pru)
    dias = set(pru.dow.unique())
    p = ParametrosCosto.desde_config()
    filas = []
    for semilla in SEMILLAS:
        emp = ev.empresa(semilla=semilla)
        base_est = ev.costo(emp, modelo, dias=dias)
        base_real = ev.costo(emp, real, dias=dias)
        for umbral in UMBRALES_MIN:
            with pronostico.usando(modelo):
                elegido = optimizar(emp.trabajadores, [], paso_min, p, umbral)
            horarios = {tid: o.hora for tid, o in elegido.items()}
            opt_est = ev.costo(emp, modelo, horarios, dias=dias)
            opt_real = ev.costo(emp, real, horarios, dias=dias)
            filas.append({
                "semilla": semilla, "umbral_min": umbral,
                "n_cambios": sum(h != t.hora_actual for t in emp.trabajadores for tid, h in horarios.items()
                                 if tid == t.id),
                "prometido_horas": base_est[0] - opt_est[0], "realizado_horas": base_real[0] - opt_real[0],
                "prometido_q": base_est[1] - opt_est[1], "realizado_q": base_real[1] - opt_real[1],
                "base_real_horas": base_real[0], "base_real_q": base_real[1],
            })
    t = pd.DataFrame(filas)
    t["realizado_sobre_prometido"] = (t.realizado_horas / t.prometido_horas.where(t.prometido_horas > 0))
    return t


def resumir(t: pd.DataFrame) -> pd.DataFrame:
    """Por umbral: medias y rango (mín–máx) entre semillas. `ratio` = realizado total / prometido total."""
    g = t.groupby("umbral_min")
    r = g.agg(
        n_cambios=("n_cambios", "mean"),
        prometido_horas=("prometido_horas", "mean"),
        realizado_horas=("realizado_horas", "mean"),
        realizado_horas_min=("realizado_horas", "min"),
        realizado_horas_max=("realizado_horas", "max"),
        prometido_q=("prometido_q", "mean"),
        realizado_q=("realizado_q", "mean"),
        realizado_q_min=("realizado_q", "min"),
        realizado_q_max=("realizado_q", "max"),
        ratio_min=("realizado_sobre_prometido", "min"),
        ratio_max=("realizado_sobre_prometido", "max"),
        base_real_horas=("base_real_horas", "mean"),
    )
    r.insert(5, "ratio", g.realizado_horas.sum() / g.prometido_horas.sum())
    r["pct_base_real"] = 100 * r.realizado_horas / r.base_real_horas
    return r


def registrar(t: pd.DataFrame, r: pd.DataFrame, estimador: str, params: dict, paso_min: int) -> None:
    import mlflow

    mlflow.set_experiment(EXPERIMENTO)
    for umbral, fila in r.iterrows():
        with mlflow.start_run(run_name=f"{estimador}_umbral_{int(umbral)}min"):
            mlflow.log_params({"estimador": estimador, **{k: str(v) for k, v in params.items()},
                               "umbral_min": umbral, "objetivo": "horas (D-20)", "paso_min": paso_min, "semillas": ",".join(map(str, SEMILLAS)),
                               "empresa": f"{ev.SEDE_DEMO}, n={ev.N_DEMO}", "teletrabajo": False,
                               "rutas": ev.RUTAS, "dias_evaluados": "los de la semana de prueba"})
            mlflow.log_metrics({k: float(v) for k, v in fila.items() if pd.notna(v)})
            for _, f in t[t.umbral_min == umbral].iterrows():
                mlflow.log_metrics({"realizado_horas_semilla": f.realizado_horas,
                                    "prometido_horas_semilla": f.prometido_horas}, step=int(f.semilla))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--estimador", default="E1")
    ap.add_argument("--ventana-min", type=int, default=10)
    ap.add_argument("--paso-min", type=int, default=30)
    a = ap.parse_args()
    params = {"ventana_min": a.ventana_min} if a.estimador in ("E1", "E2") else {}
    t = correr(a.estimador, params, a.paso_min)
    r = resumir(t)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(r.round(2).to_string())
    if os.getenv("MLFLOW_TRACKING_URI"):
        registrar(t, r, a.estimador, params, a.paso_min)
    else:
        print("MLFLOW_TRACKING_URI vacío: no se registró en MLflow.")


if __name__ == "__main__":
    main()
