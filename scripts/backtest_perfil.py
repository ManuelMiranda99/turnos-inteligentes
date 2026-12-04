"""Backtesting de los estimadores del perfil (F2, tarea 3).

Corte temporal: entrena con `perfil_entrenamiento.parquet` (4–23 nov) y evalúa contra
`perfil_prueba_60min.parquet` (semana de prueba, franjas de 60 min). Registra cada estimador en MLflow,
experimento `perfil_retraso`. Criterio del campeón: error del costo mensual de la empresa demo; en empate
(diferencia < 1 punto porcentual), el más simple.

Desde el host (MLflow del compose en :5000):
    cd services/api
    MLFLOW_TRACKING_URI=http://localhost:5000 uv run --with mlflow-skinny==2.22.* python ../../scripts/backtest_perfil.py
Desde el contenedor herramientas (MLflow ya configurado):
    docker compose --profile herramientas run --rm herramientas python scripts/backtest_perfil.py
Sin MLFLOW_TRACKING_URI solo imprime la tabla.
"""

from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

import pandas as pd

import evaluacion_perfil as ev
from modelos_perfil import entrenar

EXPERIMENTO = "perfil_retraso"
EMPATE_PP = 1.0
# (id, parámetros); el orden es de más simple a más complejo (desempate)
CANDIDATOS = [
    ("E0", {}),
    ("E1", {"ventana_min": 10}),
    ("E1", {"ventana_min": 20}),
    ("E1", {"ventana_min": 30}),
    ("E2", {"ventana_min": 10}),
    ("E2", {"ventana_min": 20}),
    ("E2", {"ventana_min": 30}),
    ("E2", {"ventana_min": 20, "grupos": ((0, 1, 2, 3, 4),)}),
    ("E3", {"k": 4}),
    ("E3", {"k": 6}),
    ("E3", {"k": 8}),
    ("E4", {}),
]


def _agrupacion(params: dict) -> str:
    grupos = params.get("grupos")
    if grupos is None:
        return "lun|mar-jue|vie"
    return "|".join("".join(str(d) for d in g) for g in grupos)


def evaluar_candidatos() -> pd.DataFrame:
    ent, pru = ev.cargar_corte()
    real = ev.a_10min(pru)
    dias = set(pru.dow.unique())
    crudo_horas = ev.a_hora(entrenar(ent, "E0"))
    comunes = set(zip(crudo_horas.route_id, crudo_horas.dow, crudo_horas.minuto))
    empresas = {s: ev.empresa(s) for s in ev.sedes()}
    costo_real = {s: ev.costo(e, real, dias=dias) for s, e in empresas.items()}

    filas = []
    for orden, (est, params) in enumerate(CANDIDATOS):
        modelo = entrenar(ent, est, **params)
        fila = {"orden": orden, "estimador": est, "ventana_min": params.get("ventana_min"),
                "k": params.get("k"), "agrupacion": _agrupacion(params) if est in ("E2", "E3") else "por_dia"}
        fila.update(ev.metricas_celdas(modelo, pru, comunes))
        errores = {}
        for s, e in empresas.items():
            h, q = ev.costo(e, modelo, dias=dias)
            hr, qr = costo_real[s]
            errores[s] = (100 * (q - qr) / qr, 100 * (h - hr) / hr, q, qr)
        pct, pct_h, q, qr = errores[ev.SEDE_DEMO]
        fila.update({"error_costo_pct": abs(pct), "error_costo_firmado_pct": pct, "error_horas_pct": abs(pct_h),
                     "costo_mes_q": q, "costo_real_mes_q": qr,
                     "error_costo_pct_5_sedes": sum(abs(v[0]) for v in errores.values()) / len(errores)})
        fila["_modelo"] = modelo
        filas.append(fila)
    return pd.DataFrame(filas)


def elegir(tabla: pd.DataFrame) -> pd.Series:
    mejor = tabla.error_costo_pct.min()
    empatados = tabla[tabla.error_costo_pct <= mejor + EMPATE_PP]
    return empatados.sort_values("orden").iloc[0]


def registrar(tabla: pd.DataFrame, campeon: pd.Series, solo: set[str] | None = None) -> None:
    import mlflow

    mlflow.set_experiment(EXPERIMENTO)
    metricas = ["mae_s", "rmse_s", "sesgo_s", "mae_comun_s", "celdas_con_prediccion", "cobertura_intervalo",
                "media_en_intervalo", "error_costo_pct", "error_costo_firmado_pct", "error_horas_pct",
                "error_costo_pct_5_sedes", "costo_mes_q", "costo_real_mes_q"]
    for _, f in tabla.iterrows():
        if solo and f.estimador not in solo:
            continue
        nombre = f"{f.estimador}" + (f"_v{int(f.ventana_min)}" if pd.notna(f.ventana_min) else "") \
            + (f"_k{int(f.k)}" if pd.notna(f.k) else "") + ("_lv" if f.agrupacion == "01234" else "")
        with mlflow.start_run(run_name=nombre) as run:
            mlflow.log_params({"estimador": f.estimador, "ventana_min": f.ventana_min, "k": f.k,
                               "agrupacion": f.agrupacion, "corte": "ent 4-23 nov | prueba 60 min",
                               "empresa": f"{ev.SEDE_DEMO}, n={ev.N_DEMO}, semilla={ev.SEMILLA_DEMO}",
                               "rutas": ev.RUTAS})
            mlflow.log_metrics({m: float(f[m]) for m in metricas})
            mlflow.set_tag("campeon", str(f.orden == campeon.orden).lower())
            with tempfile.TemporaryDirectory() as d:
                ruta = Path(d) / "pronostico_modelo.parquet"
                f._modelo.to_parquet(ruta, index=False)
                mlflow.log_artifact(str(ruta))
            if f.orden == campeon.orden:
                print(f"Campeón registrado: run {run.info.run_id} ({nombre})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--registrar-solo", nargs="*", help="ids a registrar en MLflow (p. ej. E4); por defecto, todos")
    a = ap.parse_args()
    tabla = evaluar_candidatos()
    campeon = elegir(tabla)
    cols = ["estimador", "ventana_min", "k", "agrupacion", "celdas_con_prediccion", "mae_s", "mae_comun_s",
            "rmse_s", "sesgo_s", "cobertura_intervalo", "error_costo_pct", "error_costo_firmado_pct",
            "error_costo_pct_5_sedes"]
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(tabla[cols].round(3).to_string(index=False))
    print(f"\nCampeón por error del costo mensual: {campeon.estimador} "
          f"(ventana {campeon.ventana_min}, k {campeon.k}, {campeon.agrupacion}): {campeon.error_costo_pct:.1f} %")
    if os.getenv("MLFLOW_TRACKING_URI"):
        registrar(tabla, campeon, set(a.registrar_solo or []))
    else:
        print("MLFLOW_TRACKING_URI vacío: no se registró en MLflow.")


if __name__ == "__main__":
    main()
