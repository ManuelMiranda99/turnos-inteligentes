"""DAG `reentreno_diario` (F5): el pipeline reproducible del modelo de retraso.

¿Para qué, si el recolector paró el 4-dic (D-11)? El DAG ES el pipeline: con agregados nuevos en R2
reentrena solo y publica el modelo únicamente si el backtest no empeora (D-26). Cada tarea llama un paso
de `scripts/pipeline_modelo.py` con el Python de `/opt/pipeline` (pandas, DVC y MLflow en un entorno
aparte, para no chocar con las dependencias fijadas de Airflow).
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

REPO = "/opt/airflow/repo"
CORRIDA = "/opt/airflow/corridas/{{ ts_nodash }}"
PYTHON = "/opt/pipeline/bin/python"

with DAG(
    dag_id="reentreno_diario",
    description="Agregados → backtest → entrenar → MLflow → publicar si no empeora",
    schedule="@daily",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["turnos", "modelo"],
) as dag:
    pasos = [
        ("obtener_agregados", "obtener"),
        ("backtest", "backtest"),
        ("entrenar_modelo", "entrenar"),
        ("registrar_mlflow", "registrar"),
        ("publicar", "publicar"),
    ]
    tareas = [
        BashOperator(
            task_id=tarea,
            bash_command=f"cd {REPO} && {PYTHON} scripts/pipeline_modelo.py {paso} --dir {CORRIDA}",
        )
        for tarea, paso in pasos
    ]
    for antes, despues in zip(tareas, tareas[1:]):
        antes >> despues
