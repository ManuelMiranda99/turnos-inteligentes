# Cómo corren los modelos dentro del proyecto

Los datos crudos del proyecto de tráfico (respuestas de Google por viaje) **solo existen en la máquina
de Manuel**. Ni los compañeros ni los profesores tienen acceso a ellos, y nunca se suben a git ni a R2
(D-03). Todo lo demás está diseñado para que cualquiera pueda correr, entrenar y evaluar los modelos
**solo con datos agregados**.

## Las tres capas

```
 Máquina de Manuel (única con datos crudos)        Repo / R2 (todos)                       Sistema en ejecución
 ─────────────────────────────────────────         ─────────────────────────────           ──────────────────────
 panel.parquet (proyecto de tráfico)               data/agregados/  (dvc pull)             API FastAPI
        │                                          services/api/seed/ (en git)             └─ lee pronostico_modelo.parquet
        └─► scripts/exportar_agregados.py ───────► perfil_retraso.parquet        ──┐          o perfil_retraso.parquet
            (media, p25, p75, n ≥ 3)               perfil_entrenamiento.parquet    ├─► F2: entrenar / evaluar estimadores
                                                   perfil_prueba_60min.parquet   ──┘          (cualquier integrante)
                                                                                    └─► pronostico_modelo.parquet ─► API
```

1. **Exportar (solo Manuel, una vez el 4-dic).** `scripts/exportar_agregados.py` convierte el panel en
   tablas agregadas por corredor, sentido, día de la semana y franja. Cada celda resume al menos 3
   observaciones. Se generan tres archivos:

   | Archivo | Fechas | Franja | Para qué |
   |---|---|---|---|
   | `perfil_retraso.parquet` | 4-nov a 4-dic | 10 min | Lo que usa la API (y su copia en `services/api/seed/`) |
   | `perfil_entrenamiento.parquet` | 4-nov a 23-nov | 10 min | Entrenar estimadores en F2 |
   | `perfil_prueba_60min.parquet` | 24-nov a 4-dic | 60 min | Evaluar fuera de muestra en F2 |

   La prueba se agrega por hora para que cada celda junte ≥ 3 observaciones (con 10 min habría 1–2
   y dejaría de ser un agregado). Comandos exactos en [F0](fases/F0-arranque.md).

2. **Entrenar y evaluar (cualquier integrante, F2).** Los estimadores (suavizado, agrupación de días,
   armónicos) trabajan sobre el perfil agregado de entrenamiento. Se evalúan contra el perfil de prueba
   (comparando a nivel de hora) y se registran en MLflow. El ganador se escribe como
   `pronostico_modelo.parquet`, con las mismas columnas que el perfil.

3. **Usar (la API).** `dominio/pronostico.py` busca, en orden: `data/agregados/pronostico_modelo.parquet`,
   `data/agregados/perfil_retraso.parquet` y las copias en `services/api/seed/`. No hay modelo
   "en vivo": consultar el retraso es buscar en una tabla, así que la API responde rápido y no
   necesita credenciales.

## Quién puede hacer qué

| Acción | Manuel | Compañeros | Profesor |
|---|---|---|---|
| Exportar desde el panel crudo | ✅ | ❌ | ❌ |
| `docker compose up` con el pronóstico funcionando | ✅ | ✅ | ✅ (usa `seed/`, sin llaves) |
| Bajar los agregados (`dvc pull`) | ✅ | ✅ (llaves en el `.env` del equipo) | ✅ solo lectura (`dvc pull -r r2-publico`) |
| Entrenar, evaluar y ver resultados en MLflow (`dvc repro`) | ✅ | ✅ | ✅ |
| Reentrenar con el DAG de Airflow | ✅ | ✅ | ✅ (sobre los agregados) |

## Comandos (iguales en Mac, Windows y Linux)

Todo corre en el contenedor `herramientas` (no hace falta instalar Python, DVC ni osmium):

```bash
docker compose --profile herramientas run --rm herramientas dvc pull
```
```bash
docker compose --profile herramientas run --rm herramientas dvc repro
```

Los scripts de F2 también corren ahí (registran en el MLflow del compose):

```bash
docker compose --profile herramientas run --rm herramientas python scripts/backtest_perfil.py
```
```bash
docker compose --profile herramientas run --rm herramientas python scripts/ahorro_fuera_muestra.py
```
```bash
docker compose --profile herramientas run --rm herramientas python scripts/modelos_perfil.py --estimador E1 --ventana-min 10
```

El primero compara los estimadores (experimento `perfil_retraso`), el segundo mide el ahorro fuera de
muestra (`ahorro_fuera_de_muestra`) y el tercero escribe el campeón (D-22) en
`data/agregados/pronostico_modelo.parquet`; luego se copia a `services/api/seed/` y se versiona con
`dvc add` + `dvc push`.

### Cuando lleguen agregados nuevos (p. ej. los finales del 4-dic)

No bloquean nada: se trabaja con la copia actual y al tener los nuevos **solo se reentrena el campeón**
(D-22: E1 ±10 min), sin repetir la selección. Tras `dvc pull` (o el export de Manuel):

```bash
docker compose --profile herramientas run --rm herramientas dvc repro
```
```bash
docker compose --profile herramientas run --rm herramientas dvc push
```

Luego commit de `services/api/seed/pronostico_modelo.parquet`, `dvc.lock` y `metricas/backtest.json`. Volver a correr
`backtest_perfil.py` y `ahorro_fuera_muestra.py` es opcional (actualiza las cifras de la defensa).

Desde el host (Mac/Linux) también sirve
`cd services/api` → `MLFLOW_TRACKING_URI=http://localhost:5000 uv run --with mlflow-skinny==2.22.* python ../../scripts/backtest_perfil.py`.

`dvc repro` corre las etapas de `dvc.yaml` (F5): `evaluar` (backtest del campeón → `metricas/backtest.json`,
`dvc metrics show`), `entrenar` (→ `data/agregados/pronostico_modelo.parquet`) y `copiar_seed`
(→ `services/api/seed/pronostico_modelo.parquet`, D-15). Los parámetros están en `params.yaml`; el
resultado es el mismo archivo en cualquier máquina. Después, `dvc push` sube el modelo a R2 y la API lo
toma sin reiniciarse. El DAG de Airflow (`reentreno_diario`) hace lo mismo cada día, registra la corrida
en MLflow y solo publica si el error del costo no empeora (D-26); ver [services/airflow/README.md](../services/airflow/README.md).

## Lo que se dice en la defensa

- "No compartimos datos crudos de Google; el modelo se entrena con estadísticos agregados de ≥ 3
  observaciones, y eso basta porque el producto usa un **perfil típico**, no una predicción de un día concreto."
- "Validamos fuera de muestra con semanas que el modelo no vio, también agregadas."
- Limitación: nadie fuera del equipo puede rehacer la exportación desde cero; sí puede reproducir todo lo que viene después.
