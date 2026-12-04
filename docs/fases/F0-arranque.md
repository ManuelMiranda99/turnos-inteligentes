# F0 · Arranque

| | |
|---|---|
| **Dueño** | Todos |
| **Fecha** | jueves 4-dic |
| **Depende de** | — |
| **Desbloquea** | F1, F2 y F8 (las tres empiezan el mismo día) |
| **Tiempo estimado** | 2–3 horas |

## Objetivo

Que los tres integrantes levanten el sistema con un solo comando, tengan acceso a los mismos
servicios (GitHub, OpenRouter, Cloudflare R2) y se repartan las fases. Al final del día nadie
debería estar bloqueado por un permiso o una llave.

## Ya hecho (3-dic)

- Repositorio **privado** en GitHub: `ManuelMiranda99/turnos-inteligentes`, rama `main`.
- `docker compose up --build` probado de punta a punta: Postgres, API, interfaz y MLflow arriba;
  flujo completo con la sede Trébol y 100 trabajadores (27 con cobertura, Q392/mes de ahorro).
- Decisiones tomadas: **D-09** (MCP dentro de la API) y **D-12** (métricas). Ver [decisiones.md](../decisiones.md).

## Tareas

### 1. Acceso al repositorio (Manuel)

- GitHub → Settings → Collaborators → *Add people* con el usuario de cada compañero (rol *Write*).
- El repositorio pasa a **público** en F7, antes de entregar (lo pide el enunciado). Hasta entonces, privado.
- Reglas de trabajo en git:
  - Una rama por fase: `f1-ruteo`, `f2-perfil`, `f8-plataforma`, etc.
  - Pull request a `main` al cerrar la fase (o al terminar una parte que otro necesita).
    El otro dueño que dependa de esa fase la revisa.
  - Nunca hacer commit de `.env`, `.venv`, `data/agregados/*.parquet` ni de datos crudos.

### 2. Levantar el sistema (cada integrante)

```bash
git clone https://github.com/ManuelMiranda99/turnos-inteligentes.git
```
```bash
cd turnos-inteligentes && cp .env.example .env
```

Llenar en `.env` al menos `POSTGRES_PASSWORD` (cualquier valor; es local). Luego:

```bash
docker compose up --build
```

Comprobar:
- http://localhost:8000/docs abre la documentación de la API.
- http://localhost:8000/salud responde `{"estado":"ok","pronostico_disponible":true}`.
- http://localhost:8501 abre la interfaz; crear una empresa desde una sede de prueba con 100 trabajadores.
- http://localhost:5000 abre MLflow.

Si algo falla, anotarlo en un issue de GitHub con el error completo. No arreglarlo cada uno por su lado.

### 3. Entorno sin Docker para desarrollar la API (cada integrante)

```bash
cd services/api && uv venv --python 3.12 && uv pip install -r requirements.txt -r requirements-dev.txt
```
```bash
cd services/api && .venv/bin/python -m pytest -q
```

Deben pasar las 7 pruebas. Para correr la API local contra SQLite:
`cd services/api && .venv/bin/uvicorn app.main:app --reload`.

### 4. MLflow desde la API

Verificar que el contenedor de la API llega a MLflow (lo van a necesitar F2, F4 y F5):

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://mlflow:5000/health').read())"
```

MLflow 3.x puede rechazar peticiones con un `Host` no permitido. Si pasa, fijar
`MLFLOW_VERSION=v2.22.0` en `.env` (es el valor por defecto) y anotarlo en decisiones.md.

### 5. Exportar los agregados finales (Manuel, en la noche del 4-dic)

El recolector del proyecto de tráfico se detiene el 4-dic (D-11). Después del último ciclo:

1. En el repo de tráfico, actualizar `data/processed/panel.parquet` con el pipeline de siempre.
2. Exportar los agregados:
   ```bash
   uv run --group analysis python <ruta>/turnos-inteligentes/scripts/exportar_agregados.py --panel data/processed/panel.parquet --hasta 2026-12-04
   ```
3. Copiar `data/agregados/perfil_retraso.parquet` a `services/api/seed/perfil_retraso.parquet` y hacer commit
   (es pequeño y es lo que usa la máquina del profesor, D-15).
4. Subirlo también a R2 con DVC (tarea 7).

**Nunca** subir `panel.parquet` ni respuestas de Google a git ni a R2 (D-03): solo los agregados con n ≥ 3.

### 6. OpenRouter (Manuel)

- Comprar **$10** de créditos en https://openrouter.ai.
- Crear **una llave por integrante** (se pueden revocar por separado) y pasarla por un canal privado.
  Cada uno la pone en su `.env` como `OPENROUTER_API_KEY`. Nunca en el chat del grupo ni en el repo.
- Ponerle a cada llave un límite de gasto (p. ej. $3) en el panel de OpenRouter.

### 7. Cloudflare R2 + DVC (Manuel crea la cuenta; A configura DVC)

Por qué: los datos que van a crecer (extracto de OpenStreetMap para OSRM, salidas del modelo, set de
evaluación del agente) no deben vivir en git. DVC guarda en git solo un archivo `.dvc` con el hash y
los datos van a R2. Ver **D-18**.

**Manuel, en el panel de Cloudflare:**
1. R2 → *Create bucket* → nombre `turnos-inteligentes-datos`, ubicación automática.
   (R2 puede pedir un método de pago para activarse aunque el uso quede dentro del plan gratis:
   10 GB y sin costo de descarga.)
2. En el bucket → *Settings* → *Public access* → activar la **URL pública `r2.dev`** (solo lectura).
   Anotar la URL (`https://pub-<id>.r2.dev`).
3. R2 → *Manage API tokens* → *Create API token* con permiso **Object Read & Write** limitado a ese bucket.
   Guardar `Access Key ID`, `Secret Access Key` y el `Account ID`.
4. Pasar las llaves por canal privado. El *Account ID* y la URL pública no son secretos.

**A, en el repo (una vez):**
```bash
uv tool install "dvc[s3]"
```
```bash
dvc init && dvc remote add -d r2 s3://turnos-inteligentes-datos/dvc
```
```bash
dvc remote modify r2 endpointurl https://<ACCOUNT_ID>.r2.cloudflarestorage.com && dvc remote modify r2 region auto
```
```bash
dvc remote add r2-publico https://pub-<id>.r2.dev/dvc
```

Cada integrante con llaves de escritura las guarda **solo en su máquina** (archivo `.dvc/config.local`,
que DVC no sube):
```bash
dvc remote modify --local r2 access_key_id <ACCESS_KEY_ID> && dvc remote modify --local r2 secret_access_key <SECRET>
```

Uso:
- Subir: `dvc add data/agregados/perfil_retraso.parquet && dvc push` (y commit del `.dvc`).
- Bajar con llaves: `dvc pull`. Sin llaves (profesor, CI): `dvc pull -r r2-publico`.
- Añadir al `.env.example` (sin valores secretos): `R2_ACCOUNT_ID`, `DATOS_URL_PUBLICA`.

La máquina del profesor **no necesita R2**: `docker compose up` sigue usando la copia de
`services/api/seed/` (D-15). R2 es para el equipo y para que el profesor pueda reproducir con `dvc pull`.

### 8. Repartir fases y llenar la tabla de estado

Reparto sugerido (ver [PLAN.md](../PLAN.md)):

| Integrante | Fases | Capa que defiende |
|---|---|---|
| A | F1 → F4 | Datos geográficos, ruteo, agente y MCP |
| B | F2 → F3 → F5 | Modelos, métricas, optimizador y MLOps |
| C | F8 → F6 | Producto: plataforma, interfaz y demo |

Escribir los nombres en la columna "Dueño" de PLAN.md y hacer commit.

### 9. Prueba diaria desde cero

Cada noche, alguien distinto hace `git clone` en una carpeta nueva y corre
`docker compose down -v && docker compose up --build`. Si falla, se arregla antes de seguir.
Anotar en el canal del grupo: "prueba desde cero OK, commit `abc123`".

## Terminado cuando

- [ ] Los tres tienen acceso al repo y levantaron el sistema con `docker compose up --build`.
- [ ] Los tres pasan las pruebas de la API en local.
- [ ] Cada uno tiene su llave de OpenRouter con límite de gasto.
- [ ] Bucket R2 creado, DVC configurado, `perfil_retraso.parquet` subido con `dvc push` y bajado por otro integrante con `dvc pull -r r2-publico`.
- [ ] Agregados finales exportados (noche del 4) y copia en `seed/` actualizada.
- [ ] Tabla de estado con dueños.

## Riesgos

| Riesgo | Plan B |
|---|---|
| Docker Desktop no corre en la máquina de alguien | Trabaja con el entorno local de la API (tarea 3) y prueba el compose en la de otro |
| R2 pide tarjeta y no se quiere poner | Remoto DVC local (`dvc remote add -d local /ruta/compartida`) y se documenta; R2 es mejora, no requisito |
| El panel del proyecto de tráfico no se actualiza el 4 | Se usa el export al 27-nov que ya está en `seed/` y se dice en limitaciones |
