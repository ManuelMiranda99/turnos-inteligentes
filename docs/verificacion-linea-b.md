# Verificación de la línea B (F2, F3 y F5)

Revisión del 4-dic-2026 sobre `main` (después del PR #6). Este documento sirve para que cada
integrante, o su agente (Claude Code o Codex), compruebe en **su propia máquina** que lo que entregó
la línea B funciona, y para que sepa qué le afecta de su lado.

> **Para agentes:** sigue la sección "Pasos" en orden y reporta cada fila de la tabla de resultados
> esperados como ✅ o ❌ con la salida que viste. No cambies código para que algo pase: si falla,
> repórtalo. Los comandos funcionan igual en Windows, Mac y Linux (AGENTS.md).

## Resultado de la revisión del 4-dic

| Prueba | Resultado |
|---|---|
| Pruebas de la API (`pytest`) | ✅ 44 de 44 |
| `docker compose config --quiet` y `docker compose up --build` | ✅ 5 servicios arriba (postgres, api, ui, mlflow, airflow) |
| `/salud` | ✅ `fuente_pronostico: "modelo"`, con `cargado_en` y `version` |
| Contrato `docs/openapi.json` vs. la API en vivo | ✅ idénticos (también lo cubre la prueba `test_contrato_congelado`) |
| DAG `reentreno_diario` disparado a mano | ✅ 5 tareas en ~15 s; la API recarga el modelo sin reiniciarse; el repo queda limpio |
| Clon nuevo: `dvc pull -r r2-publico` sin llaves + `dvc repro -f` | ✅ el modelo sale idéntico byte a byte (no ensucia `seed/`) |
| `backtest_perfil.py` y `ahorro_fuera_muestra.py` en el contenedor `herramientas` | ✅ eligen el mismo campeón (E1, ventana ±10 min) |
| UI: diagnóstico, optimizar y escenario "Política combinada" | ✅ empresa de prueba (100 personas, semilla 42): 127.2 h y Q3,078 al mes → ahorro de 34.2 h (12.0 por escalonar + 22.2 por teletrabajo) |
| RAM con todo arriba (`docker stats`) | ✅ ~3.2 GB después de correr el DAG (lejos del límite de 6 GB) |

## Antes de empezar: tu `.env`

Si creaste tu `.env` antes de F5, **Airflow no arranca**: exige `AIRFLOW_ADMIN_PASSWORD`. El resto del
sistema sigue funcionando, pero el contenedor `airflow` se cae. Compara tu `.env` con `.env.example` y
agrega lo que falte:

- `AIRFLOW_ADMIN_PASSWORD`: la que quieras (es solo para tu Airflow local, usuario `admin`).
- En **Linux**, además `AIRFLOW_UID` con tu id de usuario (`id -u`), para que el DAG pueda escribir en `./data`.
- `JWT_SECRET`: lo necesita F8 (línea C). Cuando entre F8, **la API no arranca sin él**.

## Pasos

### 1. Pruebas de la API

```bash
cd services/api
uv run python -m pytest -q
```

Esperado: `44 passed` (o más, si tu rama agrega pruebas). Si `test_contrato_congelado` falla, tu rama
cambió el contrato: ver "Contrato" abajo.

### 2. Levantar todo

```bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Esperado: `postgres`, `api`, `ui`, `mlflow` y `airflow` en estado `running` (la API y Postgres `healthy`).

Abrir en el navegador:

| URL | Qué revisar |
|---|---|
| http://localhost:8000/salud | `"fuente_pronostico": "modelo"`, `cargado_en` y `version` presentes |
| http://localhost:8000/docs | Endpoints de empresas, análisis, escenarios y pronóstico |
| http://localhost:8501 | Crear empresa de prueba → pestaña **Diagnóstico** dice "Fuente del pronóstico: modelo"; en **Antes / después**, "Optimizar" baja el costo |
| http://localhost:5000 | MLflow (ver el punto 5: en tu máquina puede estar vacío) |
| http://localhost:8080 | Airflow, usuario `admin` y la contraseña de tu `.env` |

### 3. Datos y pipeline DVC (sin llaves)

```bash
docker compose --profile herramientas run --rm herramientas dvc pull -r r2-publico
docker compose --profile herramientas run --rm herramientas dvc repro
docker compose --profile herramientas run --rm herramientas dvc metrics show
git status --short
```

Esperado: `dvc pull` baja 4 parquets a `data/agregados/`; `dvc repro` dice que todo está al día;
`dvc metrics show` muestra `estimador E1`, `error_costo_pct 0.16`; `git status` sin cambios.

### 4. DAG de Airflow (sin abrir la interfaz)

```bash
docker compose exec airflow airflow dags list-import-errors
docker compose exec airflow airflow dags unpause reentreno_diario
docker compose exec airflow airflow dags trigger reentreno_diario
```

Esperar ~30 s y revisar:

```bash
docker compose exec airflow airflow dags list-runs -d reentreno_diario
```

Esperado: sin errores de importación; la corrida nueva en `success`. Después, `/salud` muestra un
`cargado_en` más reciente (la API recargó el modelo sola) y `git status --short` sigue limpio.

### 5. MLflow en tu máquina

MLflow guarda las corridas en un volumen de Docker **de cada máquina**: en la tuya los experimentos
`perfil_retraso` y `ahorro_fuera_de_muestra` estarán vacíos (solo verás `reentreno_diario` si corriste
el DAG). Para llenarlos con la comparación de estimadores y el ahorro fuera de muestra:

```bash
docker compose --profile herramientas run --rm herramientas python scripts/backtest_perfil.py
docker compose --profile herramientas run --rm herramientas python scripts/ahorro_fuera_muestra.py
```

Esperado: el backtest termina con "Campeón por error del costo mensual: E1 (ventana 10…)". Para la demo
se usa el MLflow de Manuel, que ya tiene todas las corridas.

### 6. Apagar

```bash
docker compose down
```

Sin `-v`: borraría la base y MLflow. La API migra sola al arrancar (D-25), nunca hace falta borrar volúmenes.

## Qué le toca a cada línea

### Línea A (F1 → F4)

- **F1 toca código de F3.** La tarea 4 (hora de llegada a cada corredor) cambia `Tramo` en
  `dominio/cobertura.py` y `_retraso_s` en `dominio/diagnostico.py`. Para no romper el optimizador ni las
  pruebas, los campos nuevos de `Tramo` (`idx_inicio`, `offset_libre_s`) deberían tener valor por
  defecto (`0`), y `_retraso_s` sigue devolviendo `None` cuando no hay dato.
- **Las cifras van a cambiar con OSRM.** Hoy 73 de 100 trabajadores no pasan por ningún corredor porque
  las rutas son líneas rectas. Cuando entre F1, avisar a B para repetir `ahorro_fuera_muestra.py` y
  actualizar las cifras de la defensa (`docs/defensa.md`).
- **F4:** el contrato que usan las herramientas (`/diagnostico`, `/optimizar`, `/escenarios-predefinidos`,
  `POST /empresas/{id}/escenarios/{nombre}`) está congelado en `docs/openapi.json`.

### Línea C (F8 → F6)

- **F8 cambia el contrato** (cuentas, `401` en `POST /empresas`, empresas públicas). Es un cambio
  esperado: regenerar `docs/openapi.json` (ver README) para que `test_contrato_congelado` pase y
  decirlo en el PR.
- **F8 cambia `modelos.py`:** va con su migración (`scripts/nueva_migracion.py`, D-25) y pasa
  `JWT_SECRET` a la API en `docker-compose.yml`.
- **F6, cifras para las tarjetas:** el colchón medio de salida sale muy chico (0.68 min en la base y
  0.54 min con la política combinada) porque el intervalo p25–p75 del modelo es angosto
  (`docs/limitaciones.md`, punto 11). Conviene que no sea una tarjeta protagonista: el titular son las
  **horas devueltas** (D-12). La UI de Streamlit hoy pone los quetzales como titular; F6 la reemplaza.

### Línea B (pendiente)

- Exportar los agregados finales (F0, tarea 5, solo Manuel, noche del 4-dic) → `dvc repro`, `dvc push`,
  commit de `services/api/seed/pronostico_modelo.parquet`, `dvc.lock` y `metricas/backtest.json`, y
  repetir `ahorro_fuera_muestra.py` para las cifras del pitch.
- Actualizar en el README la RAM medida (dice 2.05 GB en reposo; ~3.2 GB después de correr el DAG).
