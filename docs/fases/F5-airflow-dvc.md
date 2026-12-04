# F5 · Airflow, DVC y recarga del modelo

| | |
|---|---|
| **Dueño** | B |
| **Fechas** | domingo 7 – lunes 8 |
| **Depende de** | F2 (función `entrenar`), F0 (DVC + R2 configurados) |
| **Paralelo con** | F4 (A) y F8 (C) |
| **Desbloquea** | F7 (minuto 8–9 de la demo: corrida del DAG en MLflow) |

## Objetivo

Que el modelo del producto se pueda **reproducir y reentrenar con un comando**: DVC describe el
pipeline y guarda los datos en R2; Airflow lo orquesta cada día; MLflow registra cada corrida; la API
toma el modelo nuevo sin reiniciarse. Responde a "¿para qué Airflow si los datos ya no cambian?":
el DAG es el pipeline reproducible; con datos nuevos se reentrena solo.

## Antes de empezar

- `services/airflow/README.md` y `dags/reentreno_diario.py` (esqueleto).
- `scripts/exportar_agregados.py` y `scripts/modelos_perfil.py` (F2).
- `dominio/pronostico.py`: hoy carga el parquet una vez (`lru_cache`) y nunca lo recarga.

## Tareas

### 1. Pipeline DVC (día 7)

`dvc.yaml` en la raíz:

| Etapa | Comando | Entradas | Salidas |
|---|---|---|---|
| `exportar` | `python scripts/exportar_agregados.py --panel $PANEL --hasta 2026-12-04` | panel (fuera del repo) | `data/agregados/perfil_retraso.parquet` |
| `entrenar` | `python scripts/modelos_perfil.py --estimador <campeón>` | perfil | `data/agregados/pronostico_modelo.parquet` |
| `evaluar` | `python scripts/modelos_perfil.py --backtest` | ambos | `metricas/backtest.json` (métricas DVC) |

- `params.yaml`: estimador, ventana de suavizado, fecha de corte.
- Sin el panel (máquina del profesor), `exportar` se salta y `entrenar` parte de la copia de `seed/`.
- `dvc repro` reproduce todo; `dvc push` sube las salidas a R2; `dvc metrics show` muestra el backtest.
- Documentar en el README: `dvc pull -r r2-publico && dvc repro`.

### 2. Airflow en el compose (día 7–8)

- `services/airflow/Dockerfile`: imagen oficial `apache/airflow:2.10.x-python3.12` + pandas, pyarrow,
  mlflow, dvc[s3] (fijar versiones).
- Modo `airflow standalone` (un contenedor, SQLite, sin Celery) para que pese poco.
  Usuario admin creado desde variables del `.env` (`AIRFLOW_ADMIN_PASSWORD`); no publicar la contraseña.
- Montar `./scripts`, `./data` y `./services/api/seed` en el contenedor.
- DAG `reentreno_diario` (`schedule="@daily"`, `catchup=False`), tareas:
  1. `exportar_agregados` (si hay panel; si no, `ShortCircuit` a la copia del repo).
  2. `entrenar_modelo` (llama `entrenar` de F2).
  3. `backtest` (métricas).
  4. `registrar_mlflow` (parámetros, métricas, artefacto, hash DVC del dataset como tag).
  5. `publicar` (copia el parquet a `data/agregados/` solo si el backtest no empeora más de 5 % vs. el actual).
- Puerto 8080. Si el compose completo usa demasiada RAM, Airflow va en el perfil `completo`
  (`docker compose --profile completo up`) y se explica en el README.

### 3. Recarga del modelo en la API (día 8)

- En `pronostico.py`, guardar el `mtime` del archivo cargado; en cada consulta (o cada 60 s) comprobar
  si cambió y recargar.
- `/salud` muestra `fuente_pronostico`, `cargado_en` y `version` (hash corto del archivo).
- Prueba: escribir un parquet nuevo en un directorio temporal y verificar que la API lo toma sin reiniciar.

### 4. Medir el sistema completo (día 8)

- Tiempo de `docker compose up --build` desde cero (sin caché) y RAM total con `docker stats`.
- Anotar en el README. Si pasa de 6 GB, decidir qué va al perfil `completo`.

## Pruebas

- `dvc repro` en una carpeta nueva (con `dvc pull -r r2-publico`) termina sin errores.
- El DAG corre de punta a punta en Airflow (captura de pantalla para la presentación).
- Recarga del modelo sin reiniciar la API.

## Terminado cuando

- [ ] `dvc.yaml` con 3 etapas, `params.yaml` y métricas; salidas en R2.
- [ ] DAG que corre completo y registra en MLflow.
- [ ] La API recarga el parquet; `/salud` muestra la versión.
- [ ] Tiempos y RAM medidos en el README.

## Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| Airflow pesa demasiado | Perfil `completo`; en la demo se muestra una corrida grabada |
| No da tiempo | DAG de una sola tarea: backtest + registro en MLflow (orden de recorte en PLAN.md) |
| R2 no disponible el día de la demo | El sistema no depende de R2 en tiempo de ejecución (D-15) |

## Preguntas de la defensa sobre esta fase

- ¿Para qué Airflow si los datos no cambian? → Pipeline reproducible; con datos nuevos se reentrena y solo publica si el backtest no empeora.
- ¿Para qué DVC? → Versiona los datos que no caben en git (OSM, modelos) en R2 y deja reproducir el modelo con `dvc repro`.
