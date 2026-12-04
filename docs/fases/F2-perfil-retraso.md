# F2 · Perfil de retraso y validación del ahorro

| | |
|---|---|
| **Dueño** | B |
| **Fechas** | jueves 4 – sábado 6 |
| **Depende de** | F0 (agregados finales del 4-dic; mientras tanto, la copia al 27-nov) |
| **Paralelo con** | F1 (A) y F8 (C) |
| **Desbloquea** | F3 (usa p75 suavizado para el colchón), F5 (el DAG reentrena este modelo) |
| **Decisión a cerrar** | D-14 (qué estimador usa el producto) |

## Objetivo

El "modelo" del producto es el **estimador del perfil típico de retraso** por corredor, sentido, día
de la semana y franja de 10 minutos. No pronostica una fecha concreta. Esta fase elige el estimador
con evidencia en MLflow y responde la pregunta más peligrosa de la defensa:
**"con 3–4 observaciones por franja, ¿su ahorro es real o es ruido?"**

## Antes de empezar

- `services/api/seed/perfil_retraso.parquet`: 4,285 filas con columnas
  `route_id, dow, minuto, retraso_s, p25_s, p75_s, n` (n ≥ 3; `dow` 0 = lunes; `minuto` = hora×60+min).
- `services/api/app/dominio/pronostico.py`: carga primero `pronostico_modelo.parquet` y si no existe
  `perfil_retraso.parquet`. **Lo que escribas con las mismas columnas lo usa la API sin tocar código.**
- **No necesitas el panel crudo** (solo lo tiene Manuel). Trabajas con los agregados que exporta en F0
  (ver [modelos.md](../modelos.md)), que bajas con
  `docker compose --profile herramientas run --rm herramientas dvc pull`:
  - `perfil_entrenamiento.parquet`: 4-nov a 23-nov, franjas de 10 min.
  - `perfil_prueba_60min.parquet`: 24-nov a 4-dic, franjas de **60 min** (para que cada celda tenga n ≥ 3).

## Tareas

### 1. Diagnóstico de los datos (día 4, 2 h)

Notebook `notebooks/f2_diagnostico.ipynb` (puede quedar en el repo; sin datos crudos en las salidas):
- Franjas faltantes por corredor y franja (~11 % hoy). ¿Están concentradas en la madrugada o en hora pico?
- Variabilidad entre días de la misma franja: desviación estándar y rango de p25–p75.
- ¿Lunes y viernes se comportan distinto de martes a jueves? (decide si se pueden agrupar).

### 2. Candidatos de estimador (día 4–5)

Implementar en `scripts/modelos_perfil.py`, todos con la misma salida (un DataFrame con las columnas del parquet):

| Id | Estimador | Idea |
|---|---|---|
| E0 | Perfil crudo | Media por celda (lo actual, línea base) |
| E1 | Suavizado temporal | Media móvil centrada ±20 min dentro de la celda día/corredor |
| E2 | Agrupado | Martes–jueves juntos; lunes y viernes aparte; luego E1 |
| E3 | Fourier/armónicos | Regresión con senos y cosenos de la hora + día de la semana por corredor |
| E4 | Modelo campeón del proyecto de tráfico | Reusar su implementación (se vale, instrucción del 3-dic) |
| E5 | LightGBM | Solo si sobra tiempo |

Todos deben **imputar las franjas faltantes** (hoy una franja sin dato suma 0 y el optimizador la
elige por "barata"): E1–E4 la rellenan de forma natural. Recalcular `p25_s` y `p75_s` con el mismo
suavizado (F3 usa `p75_s − retraso_s` para el colchón de salida).

Recortar a 0 el retraso negativo, igual que el export.

### 3. Backtesting en MLflow (día 5)

- Corte temporal: entrenar con `perfil_entrenamiento.parquet` y evaluar contra `perfil_prueba_60min.parquet`.
  Para comparar, promediar las predicciones de 10 min a la hora (ponderadas por `n`) antes de medir el error.
- Métricas por estimador:
  - MAE y RMSE del retraso por franja (segundos).
  - **Error del costo mensual** de la empresa demo: costo calculado con el estimador vs. con los datos
    reales de la semana de prueba. Es la métrica que importa al producto.
  - Cobertura del intervalo: % de observaciones de prueba dentro de [p25, p75] (debería rondar 50 %).
- Registrar cada corrida en MLflow, experimento `perfil_retraso`, con parámetros (estimador, ventana,
  agrupación), métricas y el parquet como artefacto. Desde el host: `MLFLOW_TRACKING_URI=http://localhost:5000`;
  desde el contenedor `herramientas` ya viene configurado (`http://mlflow:5000`).
- Elegir el campeón por error del costo mensual; en empate, el más simple.

### 4. Ahorro fuera de muestra (día 6) — la respuesta a "¿es ruido?"

1. Construir el estimador solo con `perfil_entrenamiento.parquet`.
2. Optimizar la empresa demo con ese perfil (`optimizador.optimizar`).
3. Medir el ahorro de **esos mismos horarios** con `perfil_prueba_60min.parquet` (cada viaje usa el
   retraso de la hora en que cae).
4. Comparar: ahorro prometido (dentro de muestra) vs. ahorro realizado (fuera de muestra).
5. Repetir con 5 semillas de trabajadores para tener un rango.
6. Registrar en MLflow, experimento `ahorro_fuera_de_muestra`.

Si el ahorro realizado es menos de la mitad del prometido, subir el umbral mínimo de cambio
(D-16) y repetir. La cifra que se presenta en el pitch es **la fuera de muestra**.

### 5. Entregar el campeón (día 6)

- Escribir `data/agregados/pronostico_modelo.parquet` (mismas columnas + `n` = observaciones usadas).
- Copiarlo a `services/api/seed/pronostico_modelo.parquet` y hacer commit (pequeño, D-15).
- Versionarlo en R2 con el contenedor `herramientas`: `dvc add data/agregados/pronostico_modelo.parquet` y `dvc push`.
- `/salud` y el diagnóstico deben mostrar `fuente_pronostico: "modelo"`.
- Escribir la decisión en decisiones.md (actualizar D-14) con el enlace a la corrida de MLflow.

### 6. Intervalos en la API (día 6)

- `/pronostico` ya devuelve p25 y p75: verificar que salgan del campeón.
- En el diagnóstico, el ahorro como rango: con p25 y p75 en lugar de la media (F3 lo muestra).

## Contrato que entregas

- `pronostico_modelo.parquet` con `route_id, dow, minuto, retraso_s, p25_s, p75_s, n`, sin franjas
  faltantes entre 05:00 y 20:50 de lunes a viernes.
- Función reutilizable `entrenar(perfil_agregado, estimador) -> DataFrame` en `scripts/modelos_perfil.py`
  (F5 la llama desde el DAG).

## Pruebas

- El campeón no tiene huecos en el horario cubierto ni valores negativos.
- p25 ≤ media ≤ p75 en todas las filas.
- La API arranca con el nuevo parquet y las 7 pruebas siguen pasando.

## Progreso

Lo actualiza quien trabaja la fase (o la skill `/fase`) al terminar cada tarea.
Una tarea a medias se marca `[ ]` con una nota `(en curso: …)`.

- [ ] 1. Diagnóstico de los datos (día 4, 2 h)
- [ ] 2. Candidatos de estimador (día 4–5)
- [ ] 3. Backtesting en MLflow (día 5)
- [ ] 4. Ahorro fuera de muestra (día 6) — la respuesta a "¿es ruido?"
- [ ] 5. Entregar el campeón (día 6)
- [ ] 6. Intervalos en la API (día 6)

## Terminado cuando

- [ ] 4+ estimadores comparados en MLflow con el mismo corte.
- [ ] Ahorro fuera de muestra registrado, con rango.
- [ ] Campeón escrito, en `seed/` y en R2; D-14 actualizada.

## Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| Con tan pocas semanas ningún estimador le gana al crudo | Se queda E1 (imputación) y se dice que la ganancia es por rellenar huecos |
| El ahorro fuera de muestra es casi 0 | Se presenta honesto: el valor está en teletrabajo y colchón; se sube el umbral de cambio |
| No da tiempo de E3/E4 | E0 vs E1 vs E2 alcanzan para la defensa |

## Preguntas de la defensa sobre esta fase

- ¿Por qué ese estimador? → Tabla de MLflow, criterio: error del costo mensual.
- ¿El ahorro es real? → Optimizamos con 3 semanas y medimos en la cuarta: X de Y prometido.
- Noviembre es vacaciones escolares → Sí, probable subestimación; está en limitaciones.md y el DAG recalibra con datos nuevos.
