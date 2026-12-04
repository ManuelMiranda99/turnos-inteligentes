# Turnos Inteligentes

**¿Cuánto le cuesta el tráfico a tu planilla, y qué horarios lo reducen?**

Una empresa carga a sus trabajadores (zona donde viven, salario, hora de entrada, flexibilidad,
teletrabajo). El sistema calcula las horas perdidas en congestión y su costo en quetzales, y propone
horarios escalonados o días de teletrabajo que lo reducen. Usa **pronósticos propios** de congestión
construidos con un mes de mediciones cada 10 minutos en 5 corredores de la Ciudad de Guatemala
(proyecto *Investigación en Data Science*, nov-2026).

> Google Maps y Waze le dicen a **una persona** a qué hora salir hoy. Turnos Inteligentes le dice a
> **una empresa** cuánto pierde su planilla completa y qué política de horarios le conviene.

Todos los datos de trabajadores son **de prueba** (sintéticos).

## Ejecutar (un solo comando)

```bash
cp .env.example .env        # completar POSTGRES_PASSWORD (y tu propia OPENROUTER_API_KEY para el agente)
docker compose up --build
```

| Servicio | URL |
|---|---|
| Interfaz provisional (Streamlit; se reemplaza por la web Next.js en el puerto 3000, F8) | http://localhost:8501 |
| API + documentación (FastAPI) | http://localhost:8000/docs |
| MLflow | http://localhost:5000 |
| Airflow (usuario `admin`, contraseña `AIRFLOW_ADMIN_PASSWORD` del `.env`) | http://localhost:8080 |

La API aplica las migraciones de la base al arrancar (Alembic, D-25): después de un `git pull` basta
`docker compose up --build`, sin borrar la base. Una base creada antes de las migraciones se adopta sola.

El pronóstico usa `data/agregados/` si existe y, si no, la copia agregada versionada en `services/api/seed/` (ver [data/README.md](data/README.md)).
La API revisa el archivo cada 5 s y toma un modelo nuevo sin reiniciarse; `/salud` muestra `fuente_pronostico`,
`cargado_en` y `version` (hash corto del archivo).

## Reproducir y reentrenar el modelo (F5)

El modelo se reproduce con DVC desde los agregados (nunca desde datos crudos, D-03). Sin llaves de R2:

```bash
docker compose --profile herramientas run --rm herramientas dvc pull -r r2-publico
```
```bash
docker compose --profile herramientas run --rm herramientas dvc repro
```
```bash
docker compose --profile herramientas run --rm herramientas dvc metrics show
```

`dvc.yaml` tiene tres etapas: `evaluar` (backtest → `metricas/backtest.json`), `entrenar`
(→ `data/agregados/pronostico_modelo.parquet`) y `copiar_seed` (copia en git, D-15); los parámetros
están en `params.yaml`. Con llaves (`.env` del equipo), `dvc push` sube las salidas a R2.

Airflow (http://localhost:8080) corre lo mismo cada día con el DAG `reentreno_diario`, lo registra en
MLflow y solo publica el modelo si el error del costo de la empresa demo no empeora más de 1 pp; en empate decide el MAE (D-26). Detalles en
[services/airflow/README.md](services/airflow/README.md).

### Recursos medidos (F5, 4-dic)

Mac con Apple Silicon, Docker con 10 CPU y 8 GB; imágenes base ya descargadas.

| Medida | Valor |
|---|---|
| `docker compose build --no-cache` + `docker compose up -d --wait` | 283 s (4 min 43 s) |
| RAM en reposo (`docker stats`) | **≈ 2.05 GB**: Airflow 1.24 GB, MLflow 0.59 GB, API 0.16 GB, UI 0.04 GB, Postgres 0.02 GB |
| Imágenes propias | airflow 2.2 GB, api 0.54 GB, ui 0.60 GB |

Queda lejos del límite de 6 GB, así que Airflow arranca con el resto (no hace falta un perfil `completo`).
OSRM (F1) y la web Next.js (F8) se suman cuando entren al compose.

## Arquitectura

```
Navegador ─► ui (Streamlit) ─► api (FastAPI, imagen propia) ─┬─► postgres (usuarios, empresas, trabajadores)
                                                             ├─► data/agregados (perfil / pronóstico)
                                                             ├─► osrm (ruteo OpenStreetMap)     [F1]
                                                             ├─► mlflow (modelos y LLMs)
                                                             └─► OpenRouter (agente)            [F4]
Claude Desktop / MCP Inspector ─► api /mcp (mismas herramientas que el agente)                  [F4]
cuentas de empresa (registro, JWT, aislamiento)                                                 [F8]
airflow (reentrenamiento diario) ─► data/agregados + mlflow                                     [F5]
DVC ─► Cloudflare R2 (extracto OSM, modelos; nunca datos de Google)                             [F0/F5]
```

Flujo de cálculo por trabajador:
1. **Ruta** casa → sede y sede → casa (OSRM; en desarrollo, línea recta).
2. **Cobertura**: qué corredores medidos recorre, en qué sentido y qué fracción (`dominio/cobertura.py`).
3. **Retraso** esperado en la franja de salida (ida) y de regreso (vuelta), lun-vie (`dominio/pronostico.py`).
4. **Costo** = horas × 50 % del salario por hora + combustible en congestión (`dominio/costo.py`).
5. **Optimizador**: elige la hora de entrada más barata dentro de la ventana de cada trabajador,
   respetando mínimos de presencia por área (`dominio/optimizador.py`).

## Endpoints principales

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/salud` | Estado y si hay pronóstico cargado |
| GET/POST | `/empresas` | Listar / crear empresas (sede con coordenadas) |
| GET | `/empresas/sedes-de-prueba` | Sedes ficticias en distintas zonas |
| POST | `/empresas/{id}/datos-prueba?n=100&semilla=42` | Genera trabajadores sintéticos |
| POST | `/empresas/{id}/trabajadores/csv` | Carga trabajadores desde CSV |
| GET | `/empresas/{id}/diagnostico` | Horas, costo y colchón de salida por trabajador con el horario actual |
| POST | `/empresas/{id}/optimizar` | Horario propuesto (minimiza horas, con restricciones) y ahorro separado en escalonar / teletrabajo, con reporte de equidad |
| POST | `/empresas/{id}/escenarios` | "¿Qué pasa si…?" por zona o área |
| GET | `/escenarios-predefinidos` | Escenarios con nombre (`config/escenarios_demo.yaml`) |
| POST | `/empresas/{id}/escenarios/{nombre}` | Aplica un escenario predefinido y lo compara |
| GET | `/pronostico?route_id=&dow=&hora=` | Retraso esperado en un corredor |
| POST | `/chat` | Agente (F4) |

### Contrato congelado (F3)

[`docs/openapi.json`](docs/openapi.json) es el contrato que usan el agente (F4) y la web (F6/F8). Desde F3
solo cambia con acuerdo de los tres; la prueba `test_contrato_congelado` falla si la API ya no coincide.
Para regenerarlo después de un cambio acordado:

```bash
cd services/api
uv run python -c "import json; from app.main import app; open('../../docs/openapi.json', 'w', encoding='utf-8').write(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + chr(10))"
```

## Desarrollo sin Docker

```bash
cd services/api
uv venv --python 3.12
uv pip install -r requirements.txt -r requirements-dev.txt
uv run python -m pytest -q
uv run uvicorn app.main:app --reload
```

### Cambiar el modelo de datos (D-25)

1. Editar `services/api/app/modelos.py`. Una columna NOT NULL nueva lleva `server_default` (las filas que
   ya existen necesitan un valor).
2. Generar la migración y revisarla:

   ```bash
   cd services/api
   uv run python ../../scripts/nueva_migracion.py "agregar usuarios"
   ```

3. Correr las pruebas (`test_modelos_y_migraciones_coinciden` falla si falta la migración) y hacer commit
   de `modelos.py` junto con el archivo nuevo de `app/migraciones/versions/`.
4. Si dos ramas crean la misma revisión (p. ej. las dos una `0003`), quien haga merge después renumera la
   suya: cambia `revision`, `down_revision` y el nombre del archivo.

Los mismos comandos funcionan en Windows, Mac y Linux. Las herramientas de datos (DVC, osmium,
scripts) corren en un contenedor para no instalar nada:

```bash
docker compose --profile herramientas run --rm herramientas dvc pull
```

## Documentación del proyecto

- [docs/PLAN.md](docs/PLAN.md): fases, estado y quién toma cada una; detalle de cada fase en [docs/fases/](docs/fases/).
- [docs/modelos.md](docs/modelos.md): cómo se entrenan y corren los modelos sin acceso a los datos crudos.
- [docs/decisiones.md](docs/decisiones.md): decisiones de arquitectura y de modelo.
- [docs/limitaciones.md](docs/limitaciones.md): lo que el sistema **no** hace.
- [docs/defensa.md](docs/defensa.md): preguntas probables del jurado y sus respuestas.

## Licencia

MIT. Ver [LICENSE](LICENSE).
