# F0 · Arranque

| | |
|---|---|
| **Dueño** | Todos (tareas marcadas "Manuel" las hace él) |
| **Fecha** | jueves 4-dic |
| **Depende de** | — |
| **Desbloquea** | F1, F2 y F8 (las tres empiezan el mismo día) |
| **Tiempo estimado** | 2–3 horas |

## Objetivo

Que los tres integrantes levanten el sistema con un solo comando, tengan su `.env` completo y se
repartan las fases. Al final del día nadie debería estar bloqueado por un permiso o una llave.

## Ya hecho (3-dic)

- Repositorio **privado** `ManuelMiranda99/turnos-inteligentes`; invitaciones enviadas a RodolfoIO y Cris-1908 (permiso *Write*).
- `docker compose up --build` probado de punta a punta (Postgres, API, interfaz, MLflow).
- Decisiones D-09 (MCP dentro de la API) y D-12 (métricas) tomadas.
- `main` protegida: todo entra por PR aprobado por Manuel.
- Llaves de R2 y OpenRouter de Manuel probadas; DVC configurado con R2 y los agregados al 27-nov subidos.

## Requisitos en cada computadora (Windows, Mac o Linux)

- **Docker Desktop** (en Windows, con el backend WSL 2).
- **Git**.
- **uv** (Python) solo para desarrollar la API fuera de Docker: https://docs.astral.sh/uv/
- **Node 24 LTS** solo para quien trabaje en la web (F8, F6).

Todo lo demás (DVC, osmium, scripts de datos) corre en el contenedor `herramientas`, así que los
comandos son **iguales en los tres sistemas operativos**. En Windows, usar PowerShell o la terminal de
Git Bash; no hace falta WSL para trabajar.

## Reglas de trabajo en git

- Una rama por fase con el nombre de su archivo: `f1-ruteo-cobertura`, `f2-perfil-retraso`, `f8-plataforma`, etc.
  Nunca commits directos a `main` (la rama está protegida).
- Para trabajar una fase con un agente: skill `fase` (`.agents/skills/fase/SKILL.md`). Claude Code: `/fase <A|B|C>`;
  Codex: `$fase <A|B|C>`. Las reglas para agentes están en `AGENTS.md` (Claude Code las lee vía `CLAUDE.md`).
- **Pull request a `main` revisado por Manuel**, que valida que lo hecho corresponda al plan de la fase.
  El archivo `.github/CODEOWNERS` lo asigna como revisor automáticamente.
- En la descripción del PR: qué tareas de la fase cubre (enlace al archivo de la fase) y cómo probarlo.
- Nunca hacer commit de `.env`, `.venv`, `node_modules`, `data/agregados/*.parquet` ni datos crudos.

## Tareas

### 1. Aceptar la invitación y levantar el sistema (cada integrante)

```bash
git clone https://github.com/ManuelMiranda99/turnos-inteligentes.git
```

Copiar en la raíz el `.env` que Manuel comparte por canal privado (tarea 4) y agregar la propia llave
de OpenRouter (tarea 3). Luego:

```bash
docker compose up --build
```

Comprobar:
- http://localhost:8000/docs abre la documentación de la API.
- http://localhost:8000/salud responde `{"estado":"ok","pronostico_disponible":true}`.
- http://localhost:8501 abre la interfaz provisional (Streamlit; F8 la reemplaza por Next.js en el puerto 3000). *(F6, 9-dic: Streamlit retirado; la interfaz está en http://localhost:3000.)*
- http://localhost:5000 abre MLflow.

Si algo falla, abrir un issue en GitHub con el error completo.

### 2. Desarrollar la API sin Docker (opcional, cada integrante)

```bash
cd services/api
```
```bash
uv venv --python 3.12
```
```bash
uv pip install -r requirements.txt -r requirements-dev.txt
```
```bash
uv run python -m pytest -q
```

Deben pasar las 7 pruebas. La API local (SQLite) se levanta con `uv run uvicorn app.main:app --reload`.
Estos comandos son iguales en Windows, Mac y Linux.

### 3. OpenRouter: cada integrante con su propia llave

- Cada uno crea su cuenta y su llave en https://openrouter.ai/keys, con un límite de gasto bajo
  (p. ej. $3), y la pone en su `.env` como `OPENROUTER_API_KEY`.
- El proyecto solo **recomienda** modelos ligeros (todos con soporte de herramientas, precios por
  millón de tokens de entrada / salida al 4-dic):

| Modelo | Entrada | Salida | Nota |
|---|---|---|---|
| `deepseek/deepseek-v4-flash` | $0.09 | $0.18 | Valor por defecto en `.env.example` |
| `openai/gpt-6-luna` | $0.10 | $0.50 | |
| `anthropic/claude-haiku-5.5` | $0.10 | $0.50 | |
| `qwen/qwen3.8-flash` | $0.15 | $0.47 | |
| `mistralai/mistral-small-2603` | $0.15 | $0.60 | |

Probar con cualquiera de ellos cuesta centavos. La elección final se hace en F4 con evidencia en MLflow.

### 4. Cloudflare R2: Manuel prueba las llaves y comparte el `.env`

1. Manuel llena en su `.env` (ver `.env.example`): `R2_ACCOUNT_ID`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`,
   `R2_SECRET_ACCESS_KEY` y `DATOS_URL_PUBLICA` (URL `r2.dev` del bucket, si se activó el acceso público).
2. Prueba de conexión (lista, escribe, lee y borra un objeto de prueba; no muestra secretos):
   ```bash
   docker compose --profile herramientas run --rm herramientas python scripts/probar_r2.py
   ```
3. Si todo sale `OK`, compartir el `.env` completo (sin la llave de OpenRouter de Manuel) por un canal
   privado. Cada integrante agrega su propia llave de OpenRouter.
4. **DVC ya está configurado (4-dic, PR `f0-dvc`):** remoto `r2` (por defecto, escribe con las llaves
   del `.env`) y `r2-publico` (solo lectura por la URL `r2.dev`, sin llaves). Las llaves no van en la
   configuración de DVC: el contenedor las toma del `.env` (`AWS_*` mapeadas desde `R2_*` en el compose).
   Probado: subir los tres agregados y bajarlos sin llaves ni caché, con archivos idénticos.
   Cada integrante, después de clonar y copiar el `.env`:
   ```bash
   docker compose --profile herramientas run --rm herramientas dvc pull
   ```
   En Linux, los archivos que crea el contenedor quedan como `root`; si molesta,
   `sudo chown -R $USER .` en la carpeta del repo.

La máquina del profesor **no necesita R2**: `docker compose up` usa la copia de `services/api/seed/` (D-15).

### 5. Exportar los agregados finales (Manuel, en la noche del 4-dic)

Solo Manuel tiene el panel crudo. Ver [modelos.md](../modelos.md) para el porqué.

1. En el repo de tráfico, actualizar `data/processed/panel.parquet` con el pipeline de siempre
   (después del último ciclo del recolector, D-11).
2. Desde la carpeta del repo de tráfico, con `X` = ruta a `turnos-inteligentes/scripts/exportar_agregados.py`
   y `D` = ruta a `turnos-inteligentes/data/agregados`:
   ```bash
   uv run --group analysis python X --panel data/processed/panel.parquet --hasta 2026-12-04 --salida D/perfil_retraso.parquet
   ```
   ```bash
   uv run --group analysis python X --panel data/processed/panel.parquet --hasta 2026-11-23 --salida D/perfil_entrenamiento.parquet
   ```
   ```bash
   uv run --group analysis python X --panel data/processed/panel.parquet --desde 2026-11-24 --franja-min 60 --salida D/perfil_prueba_60min.parquet
   ```
3. Copiar `perfil_retraso.parquet` a `services/api/seed/` (commit; es pequeño y lo usa el profesor).
4. Versionar los tres en R2 (ya están registrados con la versión al 27-nov; esto sube la nueva):
   ```bash
   docker compose --profile herramientas run --rm herramientas dvc add data/agregados/perfil_retraso.parquet data/agregados/perfil_entrenamiento.parquet data/agregados/perfil_prueba_60min.parquet
   ```
   ```bash
   docker compose --profile herramientas run --rm herramientas dvc push
   ```
   Commit de los `.dvc` actualizados (PR). Los compañeros los bajan con `dvc pull`.

**Nunca** subir `panel.parquet` ni respuestas de Google a git ni a R2 (D-03).

### 6. MLflow desde la API

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://mlflow:5000/health').read())"
```

Si MLflow rechaza la petición por el `Host`, dejar `MLFLOW_VERSION=v2.22.0` (valor por defecto) y anotarlo en decisiones.md.

### 7. Repartir fases

| Línea | Fases | Capa que defiende |
|---|---|---|
| A | F1 → F4 | Datos geográficos, ruteo, agente y MCP |
| B | F2 → F3 → F5 | Modelo de retraso, métricas, optimizador y MLOps |
| C | F8 → F6 | Plataforma web (Next.js) |

Escribir los nombres en la columna "Dueño" de [PLAN.md](../PLAN.md).

## Progreso

Lo actualiza quien trabaja la fase (o la skill `fase`) al terminar cada tarea.
Una tarea a medias se marca `[ ]` con una nota `(en curso: …)`.

- [ ] 1. Aceptar la invitación y levantar el sistema (cada integrante)
- [ ] 2. Desarrollar la API sin Docker (opcional, cada integrante)
- [ ] 3. OpenRouter: cada integrante con su propia llave
- [x] 4. Cloudflare R2: Manuel prueba las llaves y comparte el `.env`
- [ ] 5. Exportar los agregados finales (Manuel, en la noche del 4-dic)
- [ ] 6. MLflow desde la API
- [ ] 7. Repartir fases

## Terminado cuando

- [ ] Los tres aceptaron la invitación y levantaron el sistema con su `.env`.
- [ ] Cada uno tiene su llave de OpenRouter con límite de gasto.
- [x] `probar_r2.py` en `OK`; DVC configurado.
- [ ] Cada compañero corrió `dvc pull` con éxito.
- [ ] Agregados exportados (noche del 4), copia en `seed/` actualizada y versionados en R2.
- [ ] Dueños en la tabla de estado.

## Riesgos

| Riesgo | Plan B |
|---|---|
| Docker Desktop no corre en la máquina de alguien | Trabaja la API con uv (tarea 2) o la web con Node, y prueba el compose en otra máquina |
| R2 falla | Remoto DVC local temporal; el sistema no depende de R2 para correr |
| El panel no se actualiza el 4 | Se usa el export al 27-nov que ya está en `seed/` |
