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
cp .env.example .env        # completar POSTGRES_PASSWORD (y OPENROUTER_API_KEY desde F4)
docker compose up --build
```

| Servicio | URL |
|---|---|
| Interfaz (Streamlit) | http://localhost:8501 |
| API + documentación (FastAPI) | http://localhost:8000/docs |
| MLflow | http://localhost:5000 |

El pronóstico usa `data/agregados/` si existe y, si no, la copia agregada versionada en `services/api/seed/` (ver [data/README.md](data/README.md)).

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
| GET | `/empresas/{id}/diagnostico` | Horas y costo por trabajador con el horario actual |
| POST | `/empresas/{id}/optimizar` | Horario propuesto y ahorro |
| POST | `/empresas/{id}/escenarios` | "¿Qué pasa si…?" por zona o área |
| GET | `/pronostico?route_id=&dow=&hora=` | Retraso esperado en un corredor |
| POST | `/chat` | Agente (F4) |

## Desarrollo sin Docker

```bash
cd services/api
uv venv && uv pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
CONFIG_DIR=../../config DATA_DIR=../../data .venv/bin/uvicorn app.main:app --reload
```

## Documentación del proyecto

- [docs/PLAN.md](docs/PLAN.md): fases, estado y quién toma cada una; detalle de cada fase en [docs/fases/](docs/fases/).
- [docs/decisiones.md](docs/decisiones.md): decisiones de arquitectura y de modelo.
- [docs/limitaciones.md](docs/limitaciones.md): lo que el sistema **no** hace.
- [docs/defensa.md](docs/defensa.md): preguntas probables del jurado y sus respuestas.

## Licencia

MIT. Ver [LICENSE](LICENSE).
