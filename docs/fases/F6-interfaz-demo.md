# F6 · Interfaz de análisis, guion de la demo y video de respaldo

| | |
|---|---|
| **Dueño** | C |
| **Fechas** | lunes 8 – martes 9 |
| **Depende de** | F3 (contrato congelado), F4 (`/chat`), F8 (cuentas y páginas) |
| **Desbloquea** | F7 |

## Objetivo

Que los 10 minutos de demo corran **dos veces seguidas sin tocar nada** y que haya un video de
respaldo por si algo falla en vivo. La interfaz muestra las métricas de D-12 de forma que un gerente
de RRHH las entienda en 10 segundos.

## Antes de empezar

- `docs/openapi.json` (F3), páginas de cuenta (F8), guion de la demo en [PLAN.md](../PLAN.md).
- Empresa demo pública creada al arrancar (F8, tarea 5) con la sede elegida en F1.

## Tareas

### 1. Página Diagnóstico (día 8)

- Fila de métricas grandes (`st.metric`): **horas al mes perdidas por la planilla**, su valor en Q,
  colchón medio de salida (min), % de la planilla con cobertura.
- Mapa (pydeck o folium): trabajadores coloreados por horas perdidas, los 10 tramos de corredor
  dibujados (geometría de F1), la sede marcada. Los sin cobertura en gris.
- Barras de horas por zona y por área.
- Advertencias del diagnóstico visibles arriba (cobertura, ubicaciones aproximadas, rutas aproximadas).
- Etiqueta de la fuente del pronóstico ("modelo", "perfil histórico") en letra pequeña.

### 2. Página Antes / después (día 8)

- Controles: escenario predefinido (F3) o política propia (mínimos por área, cambio máximo, teletrabajo).
- Resultado: horas devueltas (titular), Q, colchón antes → después, ahorro separado en
  "por escalonar" y "por teletrabajo".
- Tabla de quién cambia: código, zona, área, hora actual → nueva, horas ahorradas.
- Reporte de equidad (F3) y advertencia si el ahorro se concentra en salarios altos.
- Botón "Descargar propuesta (CSV)".

### 3. Página Agente (día 8–9)

- Chat (`st.chat_message`) contra `/chat` con la empresa activa.
- Debajo de cada respuesta: restricciones interpretadas y tabla de cifras con su herramienta de origen.
  Si `verificada=false`, aviso en rojo.
- Botones con las preguntas del guion para no escribirlas en vivo.

### 4. Pulido (día 9)

- Textos en español claro, sin jerga ("colchón de salida", no "p75 − media"); tooltip con la definición.
- Estados vacíos (empresa sin trabajadores) y errores de la API mostrados con mensaje, no con trazas.
- Tiempos: cada página < 5 s con la empresa demo (`st.cache_data` para diagnósticos con TTL corto).

### 5. Guion y ensayo (día 9)

- Escribir en `docs/demo.md` el guion exacto: qué se hace clic, qué se dice y quién lo dice, por minuto
  (base en PLAN.md). Cada integrante presenta la parte de su capa.
- Correr la demo completa dos veces seguidas desde `docker compose down -v && docker compose up --build`.
- Cronometrar. Si pasa de 10 min, quitar el minuto de menor valor.

### 6. Video de respaldo (martes 9)

- Grabar la demo completa (QuickTime o OBS), 1080p, con audio.
- Subirlo a Drive/YouTube no listado y poner el enlace en el README.

## Terminado cuando

- [ ] Las tres páginas con las métricas de D-12 y advertencias.
- [ ] `docs/demo.md` con guion por minuto y responsables.
- [ ] Dos corridas seguidas sin tocar nada, desde cero.
- [ ] Video de respaldo grabado y enlazado.

## Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| `/chat` lento o falla en vivo | Caché del guion (F4) y video |
| El mapa tarda con 200 puntos | Bajar a 100 trabajadores en la demo |
