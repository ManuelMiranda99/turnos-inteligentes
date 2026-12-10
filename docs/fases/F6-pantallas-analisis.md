# F6 · Pantallas de análisis (Next.js)

| | |
|---|---|
| **Dueño** | C (Cris) |
| **Fechas** | lunes 8 – martes 9 |
| **Depende de** | F8 (base web y cuentas), F3 (contrato congelado), F4 (`/chat`) |
| **Desbloquea** | Integración final |

## Objetivo

Las pantallas donde la empresa ve su diagnóstico, prueba políticas de horario y conversa con el
agente, dentro de la aplicación Next.js de F8. Un gerente de RRHH debe entender las métricas de D-12 en
10 segundos. Al terminar, Streamlit (`services/ui`) se elimina del compose.

## Antes de empezar

- Base de la web, cliente tipado y patrón de llamadas desde el servidor (F8).
- `docs/openapi.json` congelado por F3. Regenerar tipos: `npm run api:tipos`.

## Tareas

### 1. Diagnóstico — `/empresas/[id]` (día 8)

- Tarjetas: **horas al mes perdidas por la planilla**, su valor en Q, colchón medio de salida (min),
  % de la planilla con cobertura.
- Mapa (react-leaflet): trabajadores coloreados por horas perdidas, los 10 tramos de corredor
  (geometría de F1, `GET /corredores`), la sede marcada; sin cobertura en gris.
- Barras (Recharts) de horas por zona y por área.
- Advertencias del diagnóstico arriba (cobertura, ubicaciones aproximadas). Fuente del pronóstico en letra pequeña.

### 2. Antes / después — `/empresas/[id]/optimizar` (día 8)

- Controles: escenario predefinido (F3) o política propia (mínimos por área, cambio máximo, teletrabajo).
  Formulario con zod; el envío es un Server Action que llama `/optimizar` o `/escenarios`.
- Resultado: horas devueltas (titular), Q, colchón antes → después, ahorro separado "por escalonar" y "por teletrabajo".
- Tabla de quién cambia: código, zona, área, hora actual → nueva, horas ahorradas.
- Equidad (F3): ahorro por cuartil de salario y zona; aviso si se concentra en salarios altos.
- Descargar la propuesta en CSV (Route Handler que arma el archivo).

### 3. Agente — `/empresas/[id]/agente` (día 9)

- Chat contra `/chat` (Route Handler en Next que reenvía con el token).
- Bajo cada respuesta: restricciones interpretadas y tabla de cifras con su herramienta de origen;
  aviso en rojo si `verificada=false`.
- Botones con preguntas de ejemplo.

### 4. Pulido y retiro de Streamlit (día 9)

- Textos claros ("colchón de salida", con tooltip que explica la definición).
- Estados vacíos y errores de la API con mensaje entendible (nunca trazas).
- Cada página < 5 s con la empresa demo.
- Borrar `services/ui` y su servicio del compose; actualizar README (UI en http://localhost:3000).

## Progreso

Lo actualiza quien trabaja la fase (o la skill `fase`) al terminar cada tarea.
Una tarea a medias se marca `[ ]` con una nota `(en curso: …)`.

- [x] 1. Diagnóstico — `/empresas/[id]` (día 8)
- [x] 2. Antes / después — `/empresas/[id]/optimizar` (día 8)
- [x] 3. Agente — `/empresas/[id]/agente` (día 9) — plan B: respuestas guardadas de F4 mientras `/chat` no esté en main
- [x] 4. Pulido y retiro de Streamlit (día 9) — la demo baja de 5 s desde la 2.ª visita (caché); la 1.ª tras arrancar tarda 12–21 s

## Terminado cuando

- [ ] Diagnóstico, antes/después y agente funcionando sobre la empresa demo y sobre una empresa propia. (Diagnóstico y antes/después: ✅ en ambas. Agente: ✅ demo con respuestas guardadas; F4 ya está en main (10-dic): falta probarlo en vivo, con llave de OpenRouter, sobre una empresa propia.)
- [x] `npm run build` sin errores con los tipos del contrato congelado.
- [x] Streamlit retirado; README actualizado.

## Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| `/chat` llega tarde (F4) | La pestaña muestra preguntas de ejemplo con respuestas en caché de F4 |
| El mapa tarda con 200 puntos | Agrupar marcadores o bajar a 100 trabajadores en la demo |
