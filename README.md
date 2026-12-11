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
cp .env.example .env        # completar POSTGRES_PASSWORD, JWT_SECRET (y tu propia OPENROUTER_API_KEY para el agente)
docker compose up --build
```

`JWT_SECRET` es obligatorio desde F8 (cuentas): sin él la API no arranca. Si tu `.env` es de antes,
agrégalo con `uv run python -c "import secrets; print(secrets.token_hex(32))"`.

| Servicio | URL |
|---|---|
| Plataforma web (Next.js): cuentas, alta de empresa, diagnóstico, antes/después y agente. Demo sin cuenta en `/demo` | http://localhost:3000 |
| API + documentación (FastAPI) | http://localhost:8000/docs |
| MLflow | http://localhost:5000 |
| Airflow (usuario `admin`, contraseña `AIRFLOW_ADMIN_PASSWORD` del `.env`) | http://localhost:8080 |

La API aplica las migraciones de la base al arrancar (Alembic, D-25): después de un `git pull` basta
`docker compose up --build`, sin borrar la base. Una base creada antes de las migraciones se adopta sola.

El pronóstico usa `data/agregados/` si existe y, si no, la copia agregada versionada en `services/api/seed/` (ver [data/README.md](data/README.md)).
La API revisa el archivo cada 5 s y toma un modelo nuevo sin reiniciarse; `/salud` muestra `fuente_pronostico`,
`cargado_en` y `version` (hash corto del archivo).

## Rutas reales con OpenStreetMap (F1)

Las rutas se calculan con **OSRM** y el mapa de **OpenStreetMap** (nunca Google, D-02). El compose
incluye tres servicios: `osm-descarga` (obtiene el mapa), `osrm-prep` (lo preprocesa una vez) y `osrm`
(servidor de rutas). La API los usa automáticamente (`OSRM_URL=http://osrm:5000`).

Para preparar el extracto recortado del área metropolitana (10–20 MB) y versionarlo en DVC:

```bash
docker compose --profile herramientas run --rm herramientas bash scripts/preparar_osm.sh
docker compose --profile herramientas run --rm herramientas dvc add data/osm/guatemala-metro.osm.pbf
docker compose --profile herramientas run --rm herramientas dvc push
```

En la máquina del profesor no hace falta ese paso ni DVC: `osm-descarga` baja el mapa desde
`DATOS_URL_PUBLICA` (o, si no está configurada, el extracto completo de Geofabrik) y `osrm-prep` lo
prepara la primera vez. Medido en una máquina de referencia (Linux x86_64, extracto completo de
Guatemala, 125 MB): descarga ~2 min 12 s y `osrm-prep` (extract+partition+customize, MLD) ~1 min 10 s;
RAM pico de OSRM ~376 MB durante el preproceso y `osrm-routed` ~277 MB en reposo. Reserve ~2 GB de
RAM libre para el primer arranque por holgura.

Probar el servidor (puerto 5001 solo para depurar):

```bash
curl "http://localhost:5001/route/v1/driving/-90.5329,14.6131;-90.6000,14.6300?overview=false"
```

Si una Mac con Apple Silicon no encuentra imagen `arm64` de OSRM, agregar `platform: linux/amd64` a
los servicios `osrm-prep` y `osrm` (corre por emulación; tarda más) y anotarlo en el PR.

Datos de mapa: **© OpenStreetMap contributors, ODbL** ([openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)).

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

Esta medición es de F5, con Streamlit (`ui`) todavía en el compose. Repetida el 10-dic con el compose
actual (web en lugar de Streamlit): **≈ 2.7 GB** en reposo (Airflow 1.56 GB, MLflow 0.86 GB, API 0.17 GB,
Postgres 0.06 GB, OSRM 0.06 GB, web 0.04 GB); imágenes web 0.20 GB y api 0.62 GB. Quien ya tenía la imagen de
Streamlit puede borrarla con `docker image rm turnos-inteligentes-ui`.

Queda lejos del límite de 6 GB, así que Airflow arranca con el resto (no hace falta un perfil `completo`).
OSRM (F1) y la web Next.js (F8, F6) ya están en el compose; Streamlit se retiró en F6.

## Agente y MCP (F4)

El mismo `docker compose up --build` deja dos piezas sobre las herramientas de `services/api/app/herramientas.py` (ninguna escribe en la base):

- **MCP en `http://localhost:8000/mcp`** (FastMCP, *Streamable HTTP*) para MCP Inspector o Claude Desktop; instrucciones exactas en [services/mcp/README.md](services/mcp/README.md).
- **Agente en `POST /chat`**: traduce la política de RRHH a restricciones, corre las herramientas y redacta sin inventar cifras (validador en `app/agente/validador.py`; si una cifra no tiene fuente tras un reintento, `verificada=false`). Usa OpenRouter con tu propia llave (`OPENROUTER_API_KEY`); sin llave responde 503, salvo las preguntas de ejemplo en `evaluacion/cache_ejemplos.json`, que se responden desde la caché (útil si OpenRouter falla en vivo).

Evaluación del agente (30 preguntas, varios modelos, MLflow experimento `agente`):

```bash
cd services/api
uv run python ../../scripts/generar_evaluacion_agente.py   # set + caché, desde la API (no a mano)
MLFLOW_TRACKING_URI=http://localhost:5000 uv run --with mlflow-skinny==2.22.* python ../../scripts/evaluar_agente.py
```

> El agente ejecuta `herramientas.py` directo (Plan B de F4, D-27); el MCP queda para clientes externos.

## Arquitectura

```
Navegador ─► web (Next.js) ─► api (FastAPI, imagen propia) ──┬─► postgres (usuarios, empresas, trabajadores)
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
| POST | `/chat` | Agente: política en lenguaje natural → herramientas → respuesta con cifras verificadas (F4) |
| — | `/mcp` | Servidor MCP (FastMCP) con las mismas herramientas (F4) |

### Contrato congelado (F3)

[`docs/openapi.json`](docs/openapi.json) es el contrato que usan el agente (F4) y la web (F6/F8). Desde F3
solo cambia con acuerdo de los tres; la prueba `test_contrato_congelado` falla si la API ya no coincide.

Cambios al contrato desde F3:

- **F4:** `POST /chat` acepta `historial` y devuelve `ChatOut` (respuesta, cifras con su fuente, `verificada`).
- **F8:** crear, modificar y borrar empresas pide `Authorization: Bearer …` (401 sin cuenta; 404 si la
  empresa es de otro usuario, D-19), y `POST /empresas/{id}/trabajadores/csv` devuelve
  `{importados, errores}` en lugar de la empresa. Rutas nuevas: `/auth/registro`, `/auth/token`,
  `/auth/yo` y `/plantilla.csv`.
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
