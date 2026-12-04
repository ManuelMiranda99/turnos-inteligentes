# Airflow (F5)

Airflow 2.10 en modo `standalone` (un contenedor, SQLite, sin Celery) con un solo DAG,
`reentreno_diario` (`@daily`, sin `catchup`). Arranca con el resto del sistema:

```bash
docker compose up --build
```

Interfaz en http://localhost:8080, usuario `admin` y la contraseña `AIRFLOW_ADMIN_PASSWORD` del `.env`.
En Linux, además, `AIRFLOW_UID` con tu id de usuario (`id -u`) para que el DAG pueda escribir en `./data`.

## Qué hace el DAG

Cada tarea corre un paso de [`scripts/pipeline_modelo.py`](../../scripts/pipeline_modelo.py) con el
Python de `/opt/pipeline` (pandas, DVC y MLflow con las mismas versiones que el contenedor
`herramientas`, aparte de las dependencias de Airflow). Los resultados quedan en
`/opt/airflow/corridas/<fecha>/` dentro del contenedor.

| Tarea | Qué hace |
|---|---|
| `obtener_agregados` | `dvc pull -r r2-publico` de los agregados (sin llaves). Si falla, usa los que ya hay en `data/agregados/` o la copia de `services/api/seed/` (D-15) |
| `backtest` | Entrena el campeón (`params.yaml`) con el corte 4–23 nov y lo mide contra la semana de prueba |
| `entrenar_modelo` | Entrena con todo el perfil (`entrenar` de F2) |
| `registrar_mlflow` | Experimento `reentreno_diario`: parámetros, métricas, el parquet y el md5 DVC del dataset como etiqueta |
| `publicar` | Copia el parquet a `data/agregados/` (escritura atómica) según el backtest frente a `metricas/backtest.json` (D-26): el error del costo de la empresa demo no puede empeorar más de 1 pp; en empate decide el MAE (máximo +5 %); etiqueta la corrida con `publicado` |

La API vigila el archivo y toma el modelo nuevo sin reiniciarse; `/salud` muestra su `version`.

Para correrlo a mano: en la interfaz, botón ▶ del DAG, o
`docker compose exec airflow airflow dags trigger reentreno_diario`.

## ¿Para qué, si los datos ya no cambian?

El recolector paró el 4-dic (D-11). El DAG es el pipeline reproducible: si llegan agregados nuevos a R2,
reentrena solo y publica el modelo únicamente si el backtest no empeora. Con los datos actuales cada
corrida reproduce el mismo modelo (mismo md5 que `dvc repro`).
