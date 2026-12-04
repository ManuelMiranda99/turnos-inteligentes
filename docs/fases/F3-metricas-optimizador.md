# F3 · Métricas, optimizador y escenarios

| | |
|---|---|
| **Dueño** | B |
| **Fechas** | sábado 6 – domingo 7 |
| **Depende de** | F1 (hora de llegada a corredores), F2 (p75 suavizado). Se puede empezar con lo actual. |
| **Desbloquea** | F4 (contrato de herramientas), F6 (pantallas), F8 (vistas de la plataforma) |
| **Decisiones que implementa** | D-12, D-16 (revisar), D-20 |

## Objetivo

Que los números que ve la empresa sean los acordados en D-12 y que el optimizador tome decisiones
defendibles: minimiza **horas**, respeta restricciones de presencia, no empeora a nadie y separa el
ahorro por escalonar del ahorro por teletrabajo. Al terminar, el contrato de `/diagnostico`,
`/optimizar` y `/escenarios` queda **congelado** (F4 y F6 dependen de él).

## Antes de empezar

- `dominio/diagnostico.py` (`evaluar`, `Resultado`), `dominio/optimizador.py` (`optimizar`,
  `TrabajadorOpt`, `Opcion`), `servicio.py` (`diagnostico`, `optimizar_empresa`, `escenario`, `_comparar`),
  `esquemas.py` (`DiagnosticoTrabajador`, `ResumenDiagnostico`, `OptimizarIn`, `Comparacion`).
- Las métricas acordadas (D-12, aceptadas el 3-dic):
  1. El optimizador minimiza **horas perdidas**, no quetzales (evita favorecer a quien gana más).
  2. Titular: "X horas al mes devueltas a la planilla" + su valor en Q (método de `config/costo.yaml`).
  3. Para la empresa: **colchón de salida** = minutos extra que hay que salir antes para llegar a tiempo
     3 de cada 4 días (`p75 − media`), y cuánto se reduce con el horario nuevo. No "días tarde al mes".

## Tareas

### 1. Métricas por trabajador (día 6)

En `diagnostico.evaluar` y `Resultado` agregar:

| Campo | Cálculo |
|---|---|
| `horas_mes` | (retraso ida + retraso vuelta) × días presenciales al mes / 3600 (ya existe) |
| `costo_mes_q` | `horas_mes` valoradas con `costo.costo_viaje_q` (ya existe) |
| `colchon_min` | Promedio lunes–viernes de Σ tramos fracción × (p75 − media) en la ida, en minutos |
| `minutos_libres` | Duración del viaje sin tráfico (para dar contexto: "su viaje de 25 min dura 50") |

En `esquemas.DiagnosticoTrabajador` y `ResumenDiagnostico`: `horas_mes_total`, `costo_mes_total_q`,
`colchon_medio_min`, `horas_por_persona_cubierta`.

### 2. Objetivo del optimizador en horas (día 6, D-20)

- `optimizador._costo(o)` pasa a devolver horas (con el colchón como desempate:
  `horas + 0.01 × colchon_min`).
- Reemplazar `ahorro_minimo_q` por **`ahorro_minimo_min`** (minutos al mes por persona, por defecto 15).
  Actualizar D-16 y `OptimizarIn`. Ajustar con el resultado fuera de muestra de F2.
- `Comparacion` reporta las dos: `ahorro_horas_mes` (titular) y `ahorro_mes_q` (traducción), más
  `colchon_base_min` y `colchon_escenario_min`.

### 3. Teletrabajo bien hecho (día 6)

Problemas actuales: la línea base asume 0 días de teletrabajo y no se elige **qué** días.

- Agregar `dias_teletrabajo_actuales` a `Trabajador` (modelo, esquema, CSV, generador). Línea base = esos días.
- Elegir qué días teletrabaja cada quien: los de mayor retraso para esa persona (ver costo por día en `evaluar`).
- Quien no tiene cobertura también ahorra su viaje al teletrabajar: contar su tiempo libre como ahorro
  aparte, en "horas de viaje evitadas", sin mezclarlo con "horas de tráfico".
- En `Comparacion`, separar `ahorro_por_escalonar_horas` y `ahorro_por_teletrabajo_horas`.

### 4. Restricciones (día 7)

Ya existe: mínimo de presencia por área y hora (`RestriccionCobertura`). Agregar en `OptimizarIn`:

| Restricción | Campo | Uso |
|---|---|---|
| Cambio máximo por persona | `cambio_max_min` (p. ej. 60) | Nadie se mueve más de una hora |
| Capacidad de entrada | `max_por_franja` | Parqueo o recepción: máximo de personas entrando a la misma hora |
| Nadie empeora | siempre | Si el horario nuevo de alguien tiene más horas que el actual, se rechaza |
| Áreas fijas | `areas_fijas: list[str]` | Áreas que no cambian de horario |

Reporte de **equidad** en `Comparacion`: ahorro por cuartil de salario y por zona. Si el ahorro se
concentra en el cuartil más alto, la UI lo advierte.

Mantener búsqueda exhaustiva + reparación voraz. PuLP solo si las restricciones de capacidad hacen
que la reparación falle (es lo primero que se recorta).

### 5. Escenarios predefinidos (día 7)

`config/escenarios_demo.yaml` con 4 escenarios que la UI y el agente pueden nombrar:
1. "Escalonar en 3 turnos (7:00, 7:30, 8:30)".
2. "2 días de teletrabajo a quien pueda".
3. "Mixco entra a las 9:00".
4. "Política combinada" (1 + 2 con mínimo 80 % de Ventas a las 9:00).

Endpoint `GET /escenarios-predefinidos` y `POST /empresas/{id}/escenarios/{nombre}`.

### 6. Rendimiento (día 7)

Con 500 trabajadores y rutas en caché, `/optimizar` < 5 s. Si no:
- Precalcular el retraso de cada trabajador para todos los candidatos una sola vez (ya se hace en parte).
- Vectorizar `_retraso_s` con numpy por día.

### 7. Congelar el contrato

Al terminar, exportar `openapi.json` (`curl localhost:8000/openapi.json > docs/openapi.json`),
avisar a A (F4) y C (F6/F8). Desde aquí, cambios de contrato solo con acuerdo de los tres.

## Pruebas (en `tests/test_dominio.py` y `test_api.py`)

- El escenario optimizado nunca tiene más horas totales que la base.
- Nadie empeora individualmente.
- Se respetan mínimo por área, cambio máximo y capacidad.
- No se mueve a nadie con ahorro menor al umbral (ya existe, adaptar a minutos).
- Teletrabajo: con 2 días, la persona tiene 2/5 menos días presenciales y elige los más caros.
- Tiempo de `/optimizar` con 500 trabajadores (marcar como lenta si hace falta).

## Progreso

Lo actualiza quien trabaja la fase (o la skill `/fase`) al terminar cada tarea.
Una tarea a medias se marca `[ ]` con una nota `(en curso: …)`.

- [ ] 1. Métricas por trabajador (día 6)
- [ ] 2. Objetivo del optimizador en horas (día 6, D-20)
- [ ] 3. Teletrabajo bien hecho (día 6)
- [ ] 4. Restricciones (día 7)
- [ ] 5. Escenarios predefinidos (día 7)
- [ ] 6. Rendimiento (día 7)
- [ ] 7. Congelar el contrato

## Terminado cuando

- [ ] Métricas D-12 en diagnóstico y comparación.
- [ ] Objetivo en horas; D-16 y D-20 actualizadas.
- [ ] Teletrabajo con línea base real y ahorro separado.
- [ ] Restricciones nuevas y reporte de equidad.
- [ ] Escenarios predefinidos.
- [ ] `docs/openapi.json` publicado y contrato congelado.

## Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| Restricciones de capacidad rompen la reparación voraz | Quitar capacidad (es lo primero que se recorta) |
| El colchón sale casi igual antes y después | Mostrarlo igual; es honesto. El titular son las horas |

## Preguntas de la defensa sobre esta fase

- ¿Por qué horas y no quetzales? → Optimizar Q mueve primero a quien gana más; horas es equitativo y no depende de supuestos de valoración.
- ¿Cuánto es escalonar y cuánto teletrabajo? → Separado en la comparación.
- ¿Y si el gerente no quiere mover a nadie más de 30 min? → Restricción `cambio_max_min`.
