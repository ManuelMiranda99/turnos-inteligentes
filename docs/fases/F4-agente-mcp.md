# F4 · Servidor MCP y agente "compilador de políticas"

| | |
|---|---|
| **Dueño** | A |
| **Fechas** | domingo 7 – lunes 8 |
| **Depende de** | F3 (contrato congelado). Las herramientas se pueden empezar el 6 con el contrato actual. |
| **Paralelo con** | F5 (B) y F8 (C) |
| **Desbloquea** | F6 (pantalla del agente) |
| **Decisión que implementa** | D-09 (MCP dentro de la API, aceptada el 3-dic) |

## Objetivo

Dos piezas que usan las **mismas herramientas**:
1. **Servidor MCP en `/mcp` dentro de la API.** Queda disponible para el profesor con el mismo
   `docker compose up`: puede conectar MCP Inspector o Claude Desktop y usar las herramientas.
2. **Agente** en `/chat` que convierte frases de RRHH en restricciones, corre escenarios, los compara
   y redacta la propuesta **sin inventar cifras** (validador). El agente consume las herramientas
   a través de MCP, así MCP es parte real del flujo y no decoración.

## Antes de empezar

- `servicio.py` (lo que envuelven las herramientas), `esquemas.py`, `routers/chat.py` (hoy 501).
- `docs/openapi.json` publicado por F3.
- Si F8 ya agregó cuentas: las herramientas deben respetar qué empresas ve cada usuario (ver tarea 3).
- Verificar en la documentación actual de FastMCP y de `langchain-mcp-adapters` los nombres exactos
  de las funciones antes de copiar los ejemplos de abajo: las APIs cambian entre versiones.

## Tareas

### 1. Herramientas en un solo lugar (día 6–7)

`services/api/app/herramientas.py`: funciones puras sobre `servicio.py`, con entradas y salidas Pydantic.
**Ninguna escribe en la base.**

| Herramienta | Entrada | Salida |
|---|---|---|
| `listar_empresas` | — | id, nombre, n_trabajadores |
| `diagnostico` | empresa_id | resumen D-12 + top 10 trabajadores por horas |
| `optimizar` | empresa_id, restricciones (áreas, mínimos, cambio máximo, teletrabajo) | `Comparacion` |
| `simular_escenario` | empresa_id, cambios (por zona/área: hora, días de teletrabajo) | `Comparacion` |
| `escenarios_predefinidos` | — | nombres y descripción (F3) |
| `consultar_pronostico` | corredor, sentido, día, hora | retraso medio, p25, p75 |

Reglas:
- Zonas y áreas como `Literal`/enum generados desde `config/zonas.yaml` y los datos de la empresa:
  el LLM no puede inventar "Zona 99".
- Cada salida ya trae calculados porcentajes, promedios y diferencias. El LLM no hace aritmética.
- Docstrings claros en español: son la descripción que ve el LLM.

### 2. FastMCP montado en `/mcp` (día 7)

- Agregar `fastmcp` a `requirements.txt` (fijar versión).
- `services/api/app/mcp_servidor.py`: crear el servidor y registrar cada función de `herramientas.py`
  como herramienta.
- En `main.py`, montar la app HTTP de FastMCP en `/mcp` y **combinar su lifespan** con el de FastAPI
  (FastMCP lo exige para el transporte HTTP; si no se combina, falla al primer request).
- Probar con MCP Inspector:
  ```bash
  npx @modelcontextprotocol/inspector
  ```
  Conectar a `http://localhost:8000/mcp` (transporte *Streamable HTTP*) y llamar cada herramienta.
- Probar con Claude Desktop usando `mcp-remote` como puente. Documentar la configuración exacta en
  `services/mcp/README.md` (es lo que copiará el profesor).
- **Plan B** si el montaje choca con el lifespan: servicio `mcp` en el compose con la misma imagen y
  otro `command`, puerto 8001. Anotar en D-09.

### 3. Usuarios y MCP (coordinar con C, F8)

- Sin token: las herramientas solo ven empresas **públicas** (la de la demo). Así el profesor puede
  probar MCP sin registrarse.
- Con `Authorization: Bearer <token>` en la conexión MCP: además, las empresas del usuario.
  Leer el encabezado con la utilidad de FastMCP para obtener los headers HTTP de la petición y
  validar el token con la misma función que usa F8.

### 4. Agente en `/chat` (día 7–8)

- LangChain con cliente compatible con OpenAI apuntando a OpenRouter
  (`base_url=https://openrouter.ai/api/v1`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`).
- Herramientas cargadas **desde el propio `/mcp`** con `langchain-mcp-adapters` (cliente MCP por HTTP
  a `http://localhost:8000/mcp`), reenviando el token del usuario que llama a `/chat`.
- Prompt del sistema (en `app/agente/prompt.md`):
  - Rol: asesor de horarios para RRHH. Responde en español.
  - Siempre llama herramientas antes de dar una cifra. Nunca calcula por su cuenta.
  - Convierte la política del usuario a restricciones explícitas y las **muestra** antes del resultado
    ("Entendí: Ventas mínimo 80 % a las 9:00; Mixco con 2 días de teletrabajo").
  - Compara al menos dos alternativas cuando la pregunta lo permite.
  - Menciona la cobertura y la limitación cuando aplica.
- Entrada `ChatIn`: `empresa_id`, `mensaje`, `historial` (opcional). Salida:
  `respuesta`, `restricciones_interpretadas`, `cifras: [{valor, herramienta, campo}]`, `verificada: bool`,
  `modelo`, `latencia_ms`, `costo_usd`.

### 5. Validador de cifras (día 8)

`app/agente/validador.py`:
1. Extraer todos los números de la respuesta (regex que acepte `Q12,345.60`, `12.3 %`, `45 min`, `1,200`).
2. Normalizar: quitar `Q`, comas de miles, `%`; convertir a float.
3. Buscar cada número en las salidas de las herramientas de esa conversación (recorrer el JSON),
   con tolerancia de redondeo (±0.5 en la última cifra mostrada).
4. Números triviales permitidos sin fuente: días de la semana, horas del día (7:00), cantidades
   que aparecen en la pregunta del usuario.
5. Si alguna cifra no tiene fuente: reintentar una vez pidiendo al LLM que corrija; si sigue,
   responder con `verificada=false` y marcar la cifra en la UI.

### 6. Set de evaluación y elección de LLM (día 8)

- `evaluacion/preguntas.json`: ~30 preguntas sobre la empresa demo, cada una con la respuesta esperada
  calculada por la API (no a mano) y las herramientas que debería llamar. Mezclar: diagnóstico simple,
  políticas a restricciones, comparaciones, preguntas fuera de alcance ("¿y si llueve?" → D-10).
- `scripts/evaluar_agente.py`: corre el set con 3–4 modelos de OpenRouter (uno barato, uno medio, uno
  fuerte) y registra en MLflow (experimento `agente`): exactitud de cifras, % de respuestas verificadas,
  herramienta correcta, latencia p50/p95, costo por consulta.
- Activar el tracing de LangChain en MLflow (`mlflow.langchain.autolog()`) para mostrar una traza en la demo.
- Candidatos: los modelos ligeros recomendados en F0 (`deepseek/deepseek-v4-flash`, `openai/gpt-6-luna`,
  `anthropic/claude-haiku-5.5`, `qwen/qwen3.8-flash`, `mistralai/mistral-small-2603`). Verificar en
  https://openrouter.ai/models que sigan disponibles y con soporte de herramientas.
- Cada integrante corre con **su propia llave**; el proyecto solo recomienda el modelo por defecto en
  `.env.example`. Escribir la elección en decisiones.md (D-21).
- Presupuesto: el set completo × 4 modelos no debería pasar de $2 en la llave de quien lo corra. Medirlo.

### 7. Robustez para la demo (día 8)

- Respuestas de las preguntas de ejemplo en caché (`evaluacion/cache_ejemplos.json`) por si OpenRouter falla en vivo.
- Si falta `OPENROUTER_API_KEY`: `/chat` responde 503 con mensaje claro; el resto del sistema sigue.

## Pruebas

- Cada herramienta devuelve lo mismo que el endpoint REST equivalente.
- MCP: listar herramientas y llamar `diagnostico` sobre la empresa pública sin token (prueba con el cliente MCP de FastMCP en memoria).
- Validador: casos con formatos `Q1,234.50`, `12 %`, cifra inventada (debe fallar), redondeo (debe pasar).
- Agente con un LLM simulado (respuestas fijas) para no gastar créditos en las pruebas.

## Progreso

Lo actualiza quien trabaja la fase (o la skill `fase`) al terminar cada tarea.
Una tarea a medias se marca `[ ]` con una nota `(en curso: …)`.

- [x] 1. Herramientas en un solo lugar (día 6–7) (`app/herramientas.py`: las 6 de la tabla + `aplicar_escenario_predefinido`; zonas/áreas validadas contra `zonas.yaml` y la empresa, cantidades ya calculadas en la salida)
- [x] 2. FastMCP montado en `/mcp` (día 7) (`fastmcp==3.2.0` fijado — 3.3+/4.x exigen starlette≥1 y obligarían a subir FastAPI fuera de F4 —; montado con `combine_lifespans`; instrucciones en `services/mcp/README.md`)
- [x] 3. Usuarios y MCP (coordinar con C, F8) (se lee el `Authorization: Bearer` en cada llamada MCP y el token se resuelve en `herramientas.usuario_id_desde_token`; como F8 aún no existe —sin `Empresa.publica` ni `app/seguridad.py`—, la visibilidad es hoy permisiva igual que el REST y se activa sola cuando F8 agregue esas columnas)
- [x] 4. Agente en `/chat` (día 7–8) (cliente OpenRouter por `httpx` con *tool calling* y prompt en `app/agente/prompt.md`; ejecuta `herramientas.py` directo —Plan B de esta fase, D-27—)
- [x] 5. Validador de cifras (día 8) (`app/agente/validador.py` + reintento único y `verificada=false` si persiste)
- [x] 6. Set de evaluación y elección de LLM (día 8) (set de 30 generado desde la API en `evaluacion/preguntas.json`; corrida final de 4 modelos registrada en MLflow experimento `agente` — costo total $0.17 — y elección en D-21: `anthropic/claude-haiku-5.5`. La primera corrida exploratoria destapó un bug de serialización de listas, corregido con prueba de regresión antes de la corrida final)
- [x] 7. Robustez para la demo (día 8) (`evaluacion/cache_ejemplos.json` con 4 respuestas verificadas de la demo; sin llave, `/chat` responde 503 salvo esas preguntas)

## Terminado cuando

- [ ] `/mcp` responde en el compose; probado con MCP Inspector y Claude Desktop; instrucciones en `services/mcp/README.md`. (Probado en el compose con el cliente MCP —el mismo transporte que usa el Inspector— y con curl; las instrucciones de Claude Desktop con `mcp-remote` quedaron escritas pero **no se ejecutaron aquí**: en esta máquina no hay Claude Desktop instalado, eso lo confirma quien tenga la app. **Pendiente tras integrar (10-dic):** probarlo en Claude Desktop y marcar esta casilla)
- [x] `/chat` responde las preguntas de ejemplo con cifras verificadas. (4/4 desde la caché en el compose, verificadas=true; en vivo, según la evaluación de D-21)
- [x] Comparación de LLMs en MLflow y D-21 escrita. (Experimento `agente`, 4 modelos × 30 preguntas; corrida final $0.17)
- [x] Caché de las preguntas de ejemplo y respuesta clara sin llave. (503 con mensaje si falta `OPENROUTER_API_KEY`, salvo las preguntas en caché; probado en `test_chat_sin_llave_503_y_cache`)

## Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| Montaje de FastMCP en FastAPI falla | Servicio `mcp` aparte con la misma imagen |
| `langchain-mcp-adapters` da problemas | El agente usa `herramientas.py` directo; MCP queda para clientes externos (se dice en la defensa) |
| El LLM barato no usa bien las herramientas | Elegir el medio; la tabla de MLflow lo justifica |

## Preguntas de la defensa sobre esta fase

- ¿Es un dashboard con un LLM pegado? → Sin el LLM el producto funciona; el agente traduce políticas a restricciones y no puede inventar cifras.
- ¿Por qué ese modelo? → Tabla de MLflow: exactitud, verificación, latencia, costo.
- ¿Para qué MCP? → Las mismas herramientas sirven al agente y a cualquier cliente MCP (Claude Desktop) sin escribir otra integración.
