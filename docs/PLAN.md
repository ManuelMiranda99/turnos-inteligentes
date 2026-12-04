# Plan por fases

**Entrega y presentación:** jueves 11-dic-2026 (5 min de presentación, 10 min de demo, defensa individual).
**Hoy:** 3-dic. Quedan 7 días de trabajo (4 al 10-dic).
**Alcance congelado:** lunes 8-dic. Después de esa fecha solo se arreglan errores y se prepara la demo.

Cada fase tiene su archivo con el detalle completo (tareas, archivos, contratos, pruebas, riesgos y
preguntas de la defensa) en [`docs/fases/`](fases/).

## Cómo usar este plan

- Toma la siguiente fase cuyas dependencias estén ✅, anótate en la tabla y trabaja en una rama
  (`f1-ruteo`, `f8-plataforma`…). Pull request a `main` al cerrar la fase.
- Algunas fases van **en paralelo**: con 7 días no alcanza hacerlas una tras otra.
- Al cerrar una fase, quien la hizo explica en 5 minutos a los otros dos qué hizo y por qué
  (la defensa es individual: los tres deben poder responder sobre todo).
- Una decisión nueva va a [decisiones.md](decisiones.md); una limitación, a [limitaciones.md](limitaciones.md);
  una pregunta difícil y su respuesta, a [defensa.md](defensa.md).
- **Prueba diaria desde cero:** cada noche, alguien hace `git clone` en una carpeta nueva y corre
  `docker compose up --build` sin caché. Si falla, se arregla antes de seguir.

## Estado

| Fase | Nombre | Archivo | Depende de | Fechas | Dueño | Estado |
|---|---|---|---|---|---|---|
| F0 | Arranque | [F0](fases/F0-arranque.md) | — | jue 4 | todos | 🟡 |
| F1 | Ruteo real (OSRM) y cobertura por coordenadas | [F1](fases/F1-ruteo-cobertura.md) | F0 | 4–6 | A | ⚪ |
| F2 | Perfil de retraso y ahorro fuera de muestra | [F2](fases/F2-perfil-retraso.md) | F0 | 4–6 | B | ⚪ |
| F8 | Plataforma para empresas (cuentas, alta, carga de datos) | [F8](fases/F8-plataforma.md) | F0 | 4–7 | C | ⚪ |
| F3 | Métricas, optimizador y escenarios | [F3](fases/F3-metricas-optimizador.md) | F1, F2 | 6–7 | B | ⚪ |
| F4 | Servidor MCP y agente | [F4](fases/F4-agente-mcp.md) | F3 | 7–8 | A | ⚪ |
| F5 | Airflow, DVC y recarga del modelo | [F5](fases/F5-airflow-dvc.md) | F2 | 7–8 | B | ⚪ |
| F6 | Interfaz de análisis, demo y video | [F6](fases/F6-interfaz-demo.md) | F3, F4, F8 | 8–9 | C | ⚪ |
| F7 | Cierre, presentación y ensayo | [F7](fases/F7-cierre.md) | todas | 10 | todos | ⚪ |

Leyenda: ⚪ pendiente · 🟡 en curso · ✅ completa · 🔴 bloqueada

## Calendario

```
           jue 4   vie 5   sáb 6   dom 7   lun 8   mar 9   mié 10   jue 11
A          F0 F1 ─────────────┤ F4 ────────────┤ apoyo F6  F7       entrega
B          F0 F2 ─────────────┤ F3 ───┤ F5 ────┤ apoyo F6  F7       entrega
C          F0 F8 ─────────────────────┤ apoyo  F6 ─────────┤ F7     entrega
                                              ▲ alcance congelado
```

## Reparto

Cada integrante domina una capa y la defiende; los tres deben poder responder sobre las otras.

| Integrante | Fases | Capa |
|---|---|---|
| **A** | F1 → F4 | Datos geográficos y ruteo; herramientas, MCP y agente |
| **B** | F2 → F3 → F5 | Modelo de retraso, métricas, optimizador y MLOps (MLflow, DVC, Airflow) |
| **C** | F8 → F6 | Producto: plataforma para empresas, interfaz y demo |

La plataforma (F8) es de un solo integrante y **no depende de los modelos**, por eso arranca el día 1
en paralelo. Si C se incorpora más tarde, F8 empieza a más tardar el 6 y se recorta según su archivo.

## Hecho en el esqueleto (3-dic)

- API FastAPI con empresas, trabajadores (formulario, CSV y generador de prueba), diagnóstico,
  optimizador, escenarios y pronóstico; `/chat` devuelve 501.
- Cobertura por coordenadas (`dominio/cobertura.py`) y rutas en línea recta mientras no haya OSRM.
- Perfil histórico agregado versionado en `services/api/seed/` (D-15): el compose funciona sin `data/`.
- Optimizador que no mueve a nadie sin ahorro (D-16). UI en Streamlit, Postgres y MLflow en el compose.
- 7 pruebas. `docker compose up --build` probado de punta a punta.
- Repositorio privado en GitHub. Decisiones D-09 (MCP en la API) y D-12 (métricas) tomadas.

---

## Guion de la demo (10 min)

| Min | Qué se muestra | Quién |
|---|---|---|
| 0–1 | `docker compose ps`: todos los servicios arriba; `/docs` con **Authorize** | A |
| 1–3 | Una empresa se **registra**, crea su sede y sube su planilla (CSV por zona) | C |
| 3–4 | Diagnóstico: horas al mes perdidas, su valor en Q, colchón de salida; mapa | C |
| 4–5 | Optimizar con "80 % de Ventas dentro a las 9:00": horas devueltas, quién cambia, equidad | B |
| 5–7 | **Agente:** "2 días de teletrabajo a quien pueda en Mixco y nadie entra después de las 9". Restricciones interpretadas y cifras con su herramienta; traza en MLflow | A |
| 7–8 | La misma pregunta desde Claude Desktop vía **MCP** sobre la empresa demo | A |
| 8–9 | MLflow: estimadores, ahorro **fuera de muestra**, comparación de LLMs; corrida del DAG en Airflow | B |
| 9–10 | Sede con poca cobertura: la advertencia y el límite, dichos por nosotros | B |

## Si el tiempo aprieta (recortar en este orden)

1. PuLP y restricciones de capacidad (F3).
2. Túnel de Cloudflare y asistente de alta pulido (F8): queda un formulario simple.
3. Pulido del mapa (F6).
4. LightGBM y Fourier en F2 (alcanza crudo vs. suavizado vs. agrupado).
5. Airflow reducido a un DAG de una tarea (backtest + registro en MLflow).
6. Pipeline DVC de 3 etapas → solo `dvc add` de los datos en R2.
7. OSRM, como último recurso: rutas de la demo precalculadas + línea recta calibrada.

**No se recortan:** un solo `docker compose up`, diagnóstico y optimizador, registro con aislamiento
entre empresas, `/chat` con validador, MCP en `/mcp`, comparaciones en MLflow y el ensayo de la defensa.
