# Plan por fases

**Entrega y presentación:** jueves 11-dic-2026 (5 min de presentación, 10 min de demo, defensa individual).
**Hoy:** 3-dic. Quedan 7 días de trabajo (4 al 10-dic).
**Alcance congelado:** lunes 8-dic. Después de esa fecha solo se arreglan errores y se prepara la demo.

## Cómo usar este plan

- Cada fase tiene **dueño, dependencias, tareas y cuándo termina**. Toma la siguiente fase cuyas
  dependencias estén ✅, anótate en la tabla de estado y haz commit al terminar.
- Las fases están en orden. Algunas pueden ir **en paralelo** (columna "Paralelo con"): con 7 días no
  alcanza hacerlas todas una tras otra.
- Al cerrar una fase, quien la hizo explica en 5 minutos a los otros dos qué hizo y por qué
  (la defensa es individual: los tres deben poder responder sobre todo).
- Una decisión nueva va a [decisiones.md](decisiones.md); una limitación nueva, a [limitaciones.md](limitaciones.md);
  una pregunta difícil y su respuesta, a [defensa.md](defensa.md).
- **Prueba diaria desde cero:** cada noche, alguien hace `git clone` en una carpeta nueva y corre
  `docker compose up --build` sin nada en caché. Si falla, se arregla antes de seguir.

## Estado

| Fase | Nombre | Depende de | Paralelo con | Fechas meta | Dueño | Estado |
|---|---|---|---|---|---|---|
| F0 | Arranque y decisiones del día 1 | — | — | jue 4 | todos | ⚪ |
| F1 | Ruteo real (OSRM) y cobertura por coordenadas | F0 | F2 | 4–6 | | ⚪ |
| F2 | Perfil de retraso: suavizado, modelos y ahorro fuera de muestra | F0 | F1 | 4–6 | | ⚪ |
| F3 | Métricas de costo, optimizador y escenarios | F1 | F4 (desde el 7) | 6–7 | | ⚪ |
| F4 | Agente "compilador de políticas" + validador + elección de LLM | F3 (contrato estable) | F5 | 7–8 | | ⚪ |
| F5 | MCP + Airflow + DVC | F0 (D-09), F2 | F4 | 7–8 | | ⚪ |
| F6 | Interfaz, guion de la demo y video de respaldo | F3, F4 | — | 8–9 | | ⚪ |
| F7 | Cierre: README, presentación, ensayo | todas | — | 10 | todos | ⚪ |

Leyenda: ⚪ pendiente · 🟡 en curso · ✅ completa · 🔴 bloqueada

Reparto sugerido para que cada quien domine una capa: **A** = F1 + F5 (datos, ruteo, orquestación),
**B** = F2 + F3 (modelos, costo, optimizador), **C** = F4 + F6 (agente, LLMs, interfaz). F0 y F7, todos.

## Hecho en el esqueleto (3-dic)

- API FastAPI con empresas, trabajadores (formulario, CSV y generador de prueba), diagnóstico,
  optimizador, escenarios y pronóstico; `/chat` devuelve 501.
- Cobertura por coordenadas (`dominio/cobertura.py`) y rutas en línea recta mientras no haya OSRM.
- Perfil histórico agregado versionado en `services/api/seed/` (D-15): el compose funciona sin `data/`.
- Optimizador que no mueve a nadie sin ahorro (D-16). UI en Streamlit, Postgres y MLflow en el compose.
- 7 pruebas (`services/api/tests`). Las imágenes de Docker **aún no se han construido** (F0).

---

## F0 · Arranque y decisiones del día 1 (todos, jue 4)

**Tareas**
1. Crear el repositorio **público** en GitHub y subir este esqueleto (licencia MIT incluida).
2. Cada integrante: `cp .env.example .env`, `docker compose up --build`, abrir `/docs` y la UI.
3. Fijar la etiqueta de MLflow que funcione (`MLFLOW_VERSION`) y probar que la API le llega a
   `http://mlflow:5000` (MLflow 3.x puede bloquear hosts no permitidos).
4. Correr `scripts/exportar_agregados.py` con el panel hasta el 4-dic y actualizar la copia de
   `services/api/seed/`. Nunca subir datos crudos.
5. Comprar **$10** de créditos en OpenRouter y repartir la llave por un canal privado.
6. **Decidir hoy** (no esperar a su fase), y escribirlo en decisiones.md:
   - **D-12 · qué métrica vende el producto.** Propuesta: horas de vida perdidas (bienestar) +
     **impuntualidad** (colchón necesario con p75 y días al mes que se llegaría tarde). La media sola
     da ~Q28 por persona al mes y no convence a una empresa.
   - **D-09 · dónde vive el MCP.** Propuesta: `app/herramientas.py` con funciones puras; FastMCP en `/mcp`
     dentro de la API; el agente usa las mismas herramientas.
7. Llenar la columna "Dueño" de la tabla de estado.

**Termina cuando:** los tres levantan el sistema con un comando, D-09 y D-12 están escritas.

## F1 · Ruteo real y cobertura (A, 4–6)

**Tareas**
1. `scripts/preparar_osrm.sh`: descargar el extracto de Guatemala (Geofabrik), **recortarlo al área
   metropolitana con osmium** (~10–20 MB), preprocesarlo con OSRM (`extract`, `partition`, `customize`).
   Versionar el recorte con la atribución de OpenStreetMap (ODbL).
2. En el compose: servicio `osrm-prep` (corre una vez) y `osrm` con
   `depends_on: condition: service_completed_successfully`. Verificar que la imagen tenga arm64 (Mac).
3. `scripts/construir_geometria.py`: `config/corredores_geometria.json` con OSRM desde las semillas;
   comparar su longitud con la de los corredores medidos (diferencia < 10 %).
4. **Caché de rutas de la demo** (`config/rutas_demo.json`) para que la demo no dependa de OSRM en vivo.
5. **Hora de llegada a cada corredor** (reemplaza D-13): con la posición del corredor dentro de la ruta y
   el tiempo libre acumulado, consultar el retraso a la hora en que se entra al corredor, no a la de salida de casa.
6. **Cobertura por coordenadas:** para cada sede de prueba y 200 trabajadores, % con cobertura y fracción
   media del viaje dentro de corredores. Elegir para la demo una sede alineada con los corredores
   (p. ej. Trébol con Mixco, Villa Nueva y Petapa) y otra con poca cobertura para explicar la limitación.
   Verificar 5 rutas a mano en un mapa. Calibrar `UMBRAL_M` (120 m puede tomar calles paralelas) y
   la regla del sentido (`cobertura.py`, hoy último menos primero).
7. **D-04 (decidir el 5-dic):** cifra "medida" vs "extrapolada" para tramos fuera de corredores.

**Termina cuando:** no aparece la advertencia de "rutas en línea recta", hay tabla de cobertura por sede
en `docs/cobertura.md` y D-04 está escrita.

## F2 · Perfil de retraso y validación del ahorro (B, 4–6)

El "modelo" del producto es el **estimador del perfil típico** por día y franja, no un pronóstico de
una fecha concreta. Esta fase decide cuál estimador usar con evidencia.

**Tareas**
1. **Imputar y suavizar:** faltan ~11 % de las franjas y hay n = 3–4 por celda. Hoy una franja sin dato
   suma 0 y el optimizador la elige. Probar: promedio de franjas vecinas (±20 min), agrupar mar–jue,
   y el modelo campeón del proyecto de tráfico (D-24/D-25 de ese repo).
2. Backtesting en MLflow con el mismo corte: perfil crudo, perfil suavizado, SARIMA/Fourier
   (LightGBM solo si hay tiempo). Métricas: MAE del retraso por franja y error del **costo mensual**.
3. **Ahorro fuera de muestra** (la respuesta a "¿su ahorro es real o ruido?"): optimizar con las
   semanas 1–3 y medir el ahorro con los datos de la semana 4. Registrar en MLflow.
4. Escribir el ganador como `data/agregados/pronostico_modelo.parquet` (mismas columnas) y su copia en `seed/`.
5. Intervalos (p25–p75) en `/pronostico` y el ahorro como rango en el diagnóstico.

**Termina cuando:** hay experimentos en MLflow (estimadores y ahorro fuera de muestra) y una decisión escrita.

## F3 · Métricas, optimizador y escenarios (B, 6–7)

**Tareas**
1. Implementar las métricas de D-12 (horas de vida + impuntualidad con p75).
2. **Teletrabajo bien hecho:** guardar los días de teletrabajo actuales (hoy la base asume 0); elegir
   **qué días** teletrabaja cada quien (los más caros); separar el ahorro en "por escalonar" y
   "por teletrabajo". Quien no tiene cobertura también ahorra su viaje al teletrabajar.
3. Restricciones del optimizador: presencia mínima por área y franja (ya existe), cambio máximo por
   persona, máximo de personas entrando a la misma hora (parqueo), y **equidad**: nadie empeora y se
   reporta quién gana (por salario y por zona). PuLP solo si las restricciones acoplan a muchas personas.
4. Escenarios predefinidos para la demo.
5. Pruebas: nunca empeora el costo, respeta restricciones, no mueve a nadie sin ahorro (ya hay una).
6. Tiempo de respuesta con 500 trabajadores (meta < 5 s con rutas en caché).

**Termina cuando:** `/optimizar` y `/escenarios` tienen contrato estable (F4 depende de él).

## F4 · Agente "compilador de políticas" (C, 7–8)

El agente no solo explica una tabla: convierte frases de RRHH ("Ventas entra a las 7 salvo los de
Carretera a El Salvador; 2 días de teletrabajo a Tecnología") en restricciones, corre varios
escenarios, los compara y redacta la propuesta con cifras verificadas.

**Tareas**
1. Agente con LangChain (cliente compatible con OpenAI apuntando a OpenRouter) usando las herramientas
   de `app/herramientas.py` (D-09). Implementar `/chat`.
2. **Validador de cifras:** toda cifra de la respuesta debe salir de una herramienta. Las herramientas
   devuelven ya calculados los porcentajes y promedios, y el validador normaliza formatos
   ("Q12,345.60" = 12345.6) antes de comparar. Mostrar en la UI de qué herramienta salió cada cifra.
3. Set de evaluación `evaluacion/preguntas.json` (~30 preguntas con respuesta calculada por la API).
4. Comparar 3–4 modelos en MLflow: exactitud de cifras, uso correcto de herramientas, latencia,
   costo por consulta y "% de cifras verificadas". Elegir y documentar.
5. Modelo de respaldo en `.env` y respuestas del guion en caché.
6. Opcional: informe ejecutivo de una página (diagnóstico, propuesta, ahorro, limitaciones).

**Termina cuando:** `/chat` responde el guion y hay comparación de LLMs en MLflow.

## F5 · MCP, Airflow y DVC (A, 7–8)

**Tareas**
1. FastMCP en `/mcp` (D-09). Probar con MCP Inspector y con Claude Desktop (`mcp-remote`).
2. Airflow con imagen propia (pandas, mlflow) y DAG `reentreno_diario`:
   exportar agregados → suavizar → backtest → registrar en MLflow → escribir parquet.
   Sin credenciales de GCS (máquina del profesor) procesa la copia del repo. Sin login en la demo.
   Si pesa demasiado, va en un perfil (`docker compose --profile completo up`) y se dice por qué.
3. La API recarga el parquet cuando cambia el archivo (hoy lo guarda en caché para siempre).
4. DVC como **pipeline** (`dvc.yaml`: exportar → evaluar) con remoto local; no como única fuente (D-15).
5. Medir cuánto tarda `docker compose up` desde cero y cuánta RAM usa.

**Termina cuando:** el DAG corre de punta a punta y registra en MLflow; MCP responde desde un cliente.

## F6 · Interfaz, demo y respaldo (C, 8–9)

**Tareas**
1. Crear la empresa de la demo al arrancar (semilla fija: mismos números siempre).
2. Mapa con trabajadores coloreados por costo y los corredores dibujados.
3. Antes/después por zona y por área; tabla de quién cambia de horario y cuánto ahorra.
4. Guion de la demo (ver abajo). **Grabar el video de respaldo el 9-dic.**

**Termina cuando:** la demo completa corre dos veces seguidas sin tocar nada.

## F7 · Cierre (todos, 10)

1. README final: cómo correr, arquitectura, evidencia de modelos (MLflow), limitaciones.
2. Presentación de 5 min con QR al repositorio.
3. Ensayo con [defensa.md](defensa.md): cada integrante responde sobre las capas de los otros dos.
4. Revisar que no haya llaves ni datos crudos en el historial de git. Etiqueta `v1.0`.

---

## Guion de la demo (10 min)

| Min | Qué se muestra |
|---|---|
| 0–1 | `docker compose ps`: todos los servicios arriba; `/docs` |
| 1–3 | Sede Trébol con 200 trabajadores de prueba: impuntualidad, horas perdidas y Q/mes; mapa |
| 3–5 | Optimizar con "80 % de Ventas dentro a las 9:00": antes/después y quién cambia |
| 5–7 | **Agente:** "2 días de teletrabajo a quien pueda en Mixco y nadie entra después de las 9". Cifras con su herramienta de origen; traza en MLflow |
| 7–8 | La misma pregunta desde Claude Desktop vía MCP |
| 8–9 | MLflow: estimadores del perfil, ahorro fuera de muestra, comparación de LLMs, corrida del DAG |
| 9–10 | Sede con poca cobertura: la advertencia y el límite, dichos por nosotros |

## Si el tiempo aprieta (recortar en este orden)

1. PuLP y restricciones extra (la búsqueda actual alcanza).
2. DVC (los datos dejan de cambiar el 4-dic).
3. Pulido del mapa.
4. LightGBM en F2 (comparar perfil crudo vs suavizado vs SARIMA).
5. Airflow reducido a un DAG de una tarea (backtest + registro en MLflow).
6. OSRM, como último recurso: línea recta con factor de sinuosidad calibrado con 5 rutas reales.

**No se recortan:** un solo `docker compose up`, diagnóstico y optimizador, `/chat` con validador,
comparaciones en MLflow y el ensayo de la defensa.
