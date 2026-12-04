# Airflow (fase F5)

DAG previsto `reentreno_diario`:
1. Sincronizar el panel del proyecto de tráfico desde GCS (solo lectura, credenciales por variable de entorno).
2. `scripts/exportar_agregados.py` → `data/agregados/perfil_retraso.parquet` (`dvc add`).
3. Reentrenar el modelo campeón y escribir `pronostico_modelo.parquet`.
4. Registrar la corrida en MLflow (métricas de backtesting, versión del dataset).

El recolector termina el 4-dic: después de esa fecha el DAG corre sobre datos ya guardados (ver docs/limitaciones.md).
