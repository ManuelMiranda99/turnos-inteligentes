"""Pasos del reentrenamiento del modelo de retraso (F5). Los llama el DAG `reentreno_diario` de Airflow,
uno por tarea, y también se pueden correr a mano. Cada paso deja su resultado en `--dir` (la carpeta
de la corrida) para que el siguiente lo lea:

    obtener    dvc pull -r r2-publico de los agregados; si falla, usa lo que ya hay o la copia de seed/
               → origen.json
    backtest   entrena con el corte (4–23 nov) y mide contra la semana de prueba → backtest.json
    entrenar   entrena con todo el perfil (params.yaml: modelo) → pronostico_modelo.parquet
    registrar  MLflow, experimento `reentreno_diario`: parámetros, métricas, el parquet y el hash DVC
               del dataset como etiqueta → mlflow.json
    publicar   copia el parquet a data/agregados/ SOLO si el error del costo del backtest no empeora más
               de 1 pp frente al modelo publicado (metricas/backtest.json); en empate decide el MAE, que no
               puede subir más de 5 % (D-26, params.yaml: publicar)
               → publicacion.json. La API lo toma sola, sin reiniciarse (pronostico.py).

    python scripts/pipeline_modelo.py <paso> --dir /tmp/corrida
Solo agregados (D-03); nunca llama a Google (D-02).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

import modelos_perfil  # noqa: E402

EXPERIMENTO = "reentreno_diario"
CORTE = ["perfil_entrenamiento.parquet", "perfil_prueba_60min.parquet"]
PERFIL = "perfil_retraso.parquet"
MODELO = "pronostico_modelo.parquet"


def _agregados(raiz: Path) -> Path:
    return raiz / "data" / "agregados"


def params(raiz: Path = RAIZ) -> dict:
    return yaml.safe_load((raiz / "params.yaml").read_text())


def _leer(d: Path, nombre: str) -> dict | None:
    ruta = d / nombre
    return json.loads(ruta.read_text()) if ruta.exists() else None


# Nombres de las métricas en el log de Airflow: la interfaz pinta en rojo toda línea que contiene "error",
# aunque sea INFO. Los archivos .json conservan los nombres originales (dvc metrics, pruebas, MLflow).
_NOMBRES_LOG = {"error_costo_pct": "desvio_costo_pct", "error_horas_pct": "desvio_horas_pct"}


def _escribir(d: Path, nombre: str, datos: dict) -> dict:
    d.mkdir(parents=True, exist_ok=True)
    (d / nombre).write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n")
    log = {_NOMBRES_LOG.get(k, k): v for k, v in datos.items()}
    print(f"{nombre}: {json.dumps(log, ensure_ascii=False)}")
    return datos


def md5(ruta: Path) -> str:
    return hashlib.md5(ruta.read_bytes()).hexdigest()


def hash_dvc(ruta_dvc: Path) -> str | None:
    """md5 que registra el .dvc (la versión del dataset en R2)."""
    if not ruta_dvc.exists():
        return None
    return yaml.safe_load(ruta_dvc.read_text())["outs"][0]["md5"]


# --- pasos --------------------------------------------------------------------------------------------

def obtener(d: Path, raiz: Path = RAIZ, remoto: str = "r2-publico") -> dict:
    agr = _agregados(raiz)
    objetivos = [str((agr / f"{n}.dvc").relative_to(raiz)) for n in [PERFIL, *CORTE]]
    try:
        r = subprocess.run([sys.executable, "-m", "dvc", "pull", "-r", remoto, *objetivos], cwd=raiz, capture_output=True,
                           text=True, timeout=600)
        ok, detalle = r.returncode == 0, (r.stdout + r.stderr).strip()[-500:]
    except (OSError, subprocess.TimeoutExpired) as e:
        ok, detalle = False, str(e)
    fuente = "dvc" if ok else "local"
    if not (agr / PERFIL).exists():
        semilla = raiz / "services" / "api" / "seed" / PERFIL
        agr.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(semilla, agr / PERFIL)
        fuente = "seed"
    if not ok:
        print(f"dvc pull falló, se usa la copia {fuente}: {detalle}")
    return _escribir(d, "origen.json", {
        "fuente": fuente,
        "dataset_md5": md5(agr / PERFIL),
        "dataset_md5_dvc": hash_dvc(agr / f"{PERFIL}.dvc"),
        "corte_disponible": all((agr / n).exists() for n in CORTE),
    })


def backtest(d: Path, raiz: Path = RAIZ) -> dict:
    p = params(raiz)["modelo"]
    if not all((_agregados(raiz) / n).exists() for n in CORTE):
        return _escribir(d, "backtest.json", {"disponible": False,
                                              "motivo": "faltan los agregados de entrenamiento/prueba"})
    m = modelos_perfil.backtest(p["estimador"], p["ventana_min"], p.get("k", 6))
    return _escribir(d, "backtest.json", {"disponible": True, **m})


def entrenar(d: Path, raiz: Path = RAIZ) -> dict:
    p = params(raiz)["modelo"]
    modelo = modelos_perfil.entrenar(pd.read_parquet(_agregados(raiz) / PERFIL), p["estimador"],
                                     ventana_min=p["ventana_min"], k=p.get("k", 6))
    d.mkdir(parents=True, exist_ok=True)
    modelo.to_parquet(d / MODELO, index=False)
    return _escribir(d, "entrenamiento.json", {"filas": len(modelo), "md5": md5(d / MODELO), **p})


def registrar(d: Path, raiz: Path = RAIZ) -> dict:
    if not os.getenv("MLFLOW_TRACKING_URI"):
        return _escribir(d, "mlflow.json", {"run_id": None, "motivo": "MLFLOW_TRACKING_URI vacío"})
    import mlflow

    p = params(raiz)
    origen, bt = _leer(d, "origen.json") or {}, _leer(d, "backtest.json") or {}
    mlflow.set_experiment(EXPERIMENTO)
    with mlflow.start_run(run_name=f"{p['modelo']['estimador']}_v{p['modelo']['ventana_min']}") as run:
        mlflow.log_params({**p["modelo"], "corte": p["corte"]["fecha"],
                           **{f"publicar_{k}": v for k, v in p["publicar"].items()}})
        mlflow.log_metrics({k: float(v) for k, v in bt.items() if isinstance(v, (int, float))
                            and not isinstance(v, bool)})
        mlflow.set_tags({"dataset_md5": origen.get("dataset_md5"), "dataset_md5_dvc": origen.get("dataset_md5_dvc"),
                         "fuente_datos": origen.get("fuente"), "backtest": str(bt.get("disponible", False)).lower()})
        mlflow.log_artifact(str(d / MODELO))
        return _escribir(d, "mlflow.json", {"run_id": run.info.run_id})


def decidir(nuevo: dict, actual: dict | None, publicar: dict) -> tuple[bool, str]:
    """¿Se publica el modelo nuevo? (D-26). Métrica principal: error del costo mensual de la empresa demo
    (lo que ve quien decide). Si empata (diferencia ≤ `empate_costo_pp`, el mismo criterio de F2 para
    elegir el campeón), decide el MAE por franja: no puede subir más de `max_empeora_mae_pct`."""
    if not nuevo.get("disponible", True):
        return False, "sin backtest: no hay evidencia para reemplazar el modelo publicado"
    if not actual or "error_costo_pct" not in actual:
        return True, "no hay métricas del modelo publicado"
    tol_pp, tol_mae = publicar["empate_costo_pp"], publicar["max_empeora_mae_pct"]
    dif = nuevo["error_costo_pct"] - actual["error_costo_pct"]
    costo = f"desvío del costo {nuevo['error_costo_pct']:.2f} % vs {actual['error_costo_pct']:.2f} % ({dif:+.2f} pp)"
    if dif < -tol_pp:
        return True, f"{costo}: mejora"
    if dif > tol_pp:
        return False, f"{costo}: empeora más de {tol_pp} pp, se conserva el modelo publicado"
    if "mae_s" not in actual:
        return True, f"{costo}: empate, sin MAE del modelo publicado"
    cambio = 100 * (nuevo["mae_s"] - actual["mae_s"]) / actual["mae_s"]
    mae = f"MAE {nuevo['mae_s']:.1f} s vs {actual['mae_s']:.1f} s ({cambio:+.1f} %)"
    if cambio <= tol_mae:
        return True, f"{costo}: empate; {mae}"
    return False, f"{costo}: empate; {mae} empeora más de {tol_mae} %, se conserva el modelo publicado"


def _copiar_atomico(origen: Path, destino: Path) -> None:
    """Escribe a un temporal en la misma carpeta y lo renombra: la API nunca ve un archivo a medias."""
    tmp = destino.with_name(f".{destino.name}.tmp")
    shutil.copyfile(origen, tmp)
    os.replace(tmp, destino)


def publicar(d: Path, raiz: Path = RAIZ) -> dict:
    p = params(raiz)
    metricas = raiz / "metricas" / "backtest.json"
    actual = json.loads(metricas.read_text()) if metricas.exists() else None
    nuevo = _leer(d, "backtest.json") or {"disponible": False}
    ok, motivo = decidir(nuevo, actual, p["publicar"])
    if ok:
        _copiar_atomico(d / MODELO, _agregados(raiz) / MODELO)
        datos = {"estimador": p["modelo"]["estimador"], "ventana_min": p["modelo"]["ventana_min"],
                 "corte": p["corte"]["fecha"], **{k: v for k, v in nuevo.items() if k != "disponible"}}
        tmp = metricas.with_name(".backtest.json.tmp")
        metricas.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, metricas)
    run_id = (_leer(d, "mlflow.json") or {}).get("run_id")
    if run_id:
        from mlflow import MlflowClient

        MlflowClient().set_tag(run_id, "publicado", str(ok).lower())
    return _escribir(d, "publicacion.json", {"publicado": ok, "motivo": motivo})


PASOS = {"obtener": obtener, "backtest": backtest, "entrenar": entrenar, "registrar": registrar,
         "publicar": publicar}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paso", choices=PASOS)
    ap.add_argument("--dir", type=Path, required=True, help="carpeta de la corrida")
    a = ap.parse_args()
    PASOS[a.paso](a.dir)


if __name__ == "__main__":
    main()
