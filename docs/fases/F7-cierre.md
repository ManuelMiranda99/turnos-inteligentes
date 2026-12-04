# F7 · Cierre, presentación y ensayo

| | |
|---|---|
| **Dueño** | Todos |
| **Fecha** | miércoles 10 (entrega jueves 11) |
| **Depende de** | Todas las fases |

## Objetivo

Entregar un repositorio público que el profesor pueda clonar y levantar con un comando, una
presentación de 5 minutos y un equipo donde **cada integrante puede defender cualquier capa**
(la defensa es individual y vale 25 de 40 puntos con la demo).

## Tareas

### 1. Repositorio (mañana)

- [ ] README final: problema, solución, cómo correr (`cp .env.example .env` + `docker compose up --build`),
      arquitectura (diagrama), endpoints, cómo conectar MCP, cómo reproducir con DVC, evidencia de MLflow
      (capturas), enlace al video, limitaciones, atribución de OpenStreetMap, licencia.
- [ ] `.env.example` completo y comentado; ninguna llave real.
- [ ] Revisar el historial de git: `git log -p | grep -iE "sk-or-|secret|password="` no debe encontrar valores reales.
      Si aparece algo, rotar la llave (no basta con borrarla del historial).
- [ ] Revisar que no haya datos crudos de Google: `git ls-files | grep -iE "panel|raw|google"`.
- [ ] Prueba final desde cero en una máquina que no sea la de quien hizo los últimos cambios.
- [ ] **Hacer público el repositorio** (Settings → General → Change visibility) y etiqueta `v1.0`.

### 2. Presentación de 5 minutos (mañana)

| Min | Contenido | Quién |
|---|---|---|
| 0–1 | Problema: el tráfico como costo oculto de la planilla; contexto de horarios escalonados (verificar fuentes en defensa.md) | A |
| 1–2 | Solución: plataforma B2B; "Waze optimiza un viaje, nosotros una planilla" | C |
| 2–3 | Cómo funciona: datos propios agregados + OSM + modelo + optimizador + agente + MCP | B |
| 3–4 | Resultado de la empresa demo: horas devueltas, Q, colchón; ahorro **fuera de muestra** | B |
| 4–5 | Arquitectura y herramientas del curso (FastAPI, Docker, MLflow, Airflow, DVC, LangChain, MCP); limitaciones; QR al repo | A / C |

### 3. Ensayo de la defensa (tarde)

- Cada integrante responde las 12 preguntas de [defensa.md](../defensa.md) **sobre las capas de los otros dos**.
- Ronda de preguntas "malas": el que hizo la fase hace la pregunta más difícil que se le ocurra a otro.
- Ensayo completo cronometrado: 5 min de presentación + 10 min de demo, dos veces.

### 4. Logística del día 11

- Laptop de la demo con el sistema levantado **antes** de entrar, imágenes ya construidas, sin depender del wifi
  (OSRM y rutas en caché; agente con caché del guion).
- Video de respaldo descargado en la laptop.
- Opcional: túnel de Cloudflare a la UI si se quiere que el jurado la abra desde el celular (F8, tarea 6).

## Terminado cuando

- [ ] Repositorio público, `v1.0`, prueba desde cero OK.
- [ ] Presentación lista y ensayada.
- [ ] Los tres respondieron todas las preguntas de defensa.md.
