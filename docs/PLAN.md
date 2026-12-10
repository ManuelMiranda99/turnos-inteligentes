# Plan por fases

**Entrega:** jueves 11-dic-2026. **Trabajo por fases:** 4 al 9-dic.
**Alcance congelado:** lunes 8-dic. Después de esa fecha solo se arreglan errores.

Cada fase tiene su archivo con el detalle completo (tareas, archivos, contratos, pruebas y riesgos)
en [`docs/fases/`](fases/). Cómo se entrenan y corren los modelos sin acceso a los datos crudos:
[modelos.md](modelos.md).

## Cómo trabajamos

- Toma la siguiente fase de tu línea cuyas dependencias estén ✅ y márcala 🟡.
- Una rama por fase, con el nombre del archivo de la fase (`f1-ruteo-cobertura`, `f8-plataforma`…).
  Nunca commits directos a `main`.
- **Forma recomendada de trabajar:** la skill `fase` (`.agents/skills/fase/SKILL.md`): en Claude Code
  `/fase <A|B|C>`, en Codex `$fase <A|B|C>`. Reglas para agentes en `AGENTS.md`.
  Revisa el estado, sigue donde se quedó, corre pruebas, marca casillas y abre o actualiza el PR.
  Sin Claude Code: `python scripts/estado_fase.py <A|B|C>` muestra el mismo estado.
- **Pull request a `main` revisado por Manuel**, que valida que esté acorde al plan de la fase
  (`.github/CODEOWNERS` lo asigna solo). En el PR: qué tareas cubre y cómo probarlo.
- Al cerrar una fase, quien la hizo explica en 5 minutos a los otros dos qué hizo y por qué
  (la defensa es individual).
- Una decisión nueva va a [decisiones.md](decisiones.md); una limitación del modelo, a
  [limitaciones.md](limitaciones.md); una pregunta difícil y su respuesta, a [defensa.md](defensa.md).
- **Comandos multiplataforma:** todo funciona igual en Windows, Mac y Linux. Lo que no es Python ni
  Node (DVC, osmium, descargas) corre en el contenedor `herramientas`:
  `docker compose --profile herramientas run --rm herramientas <comando>`.
- **OpenRouter:** cada integrante usa su propia llave; el proyecto solo recomienda modelos ligeros (F0).

## Estado

| Fase | Nombre | Archivo | Depende de | Fechas | Línea | Dueño | Estado |
|---|---|---|---|---|---|---|---|
| F0 | Arranque | [F0](fases/F0-arranque.md) | — | jue 4 | todos | todos | 🟡 |
| F1 | Ruteo real (OSRM) y cobertura por coordenadas | [F1](fases/F1-ruteo-cobertura.md) | F0 | 4–6 | A | Rodolfo | ✅ |
| F2 | Perfil de retraso y ahorro fuera de muestra | [F2](fases/F2-perfil-retraso.md) | F0 | 4–6 | B | Manuel | ✅ |
| F8 | Plataforma web para empresas (Next.js) | [F8](fases/F8-plataforma.md) | F0 | 4–7 | C | Cris | ✅ |
| F3 | Métricas, optimizador y escenarios | [F3](fases/F3-metricas-optimizador.md) | F1, F2 | 6–7 | B | Manuel | ✅ |
| F4 | Servidor MCP y agente | [F4](fases/F4-agente-mcp.md) | F3 | 7–8 | A | Rodolfo | 🟡 |
| F5 | Airflow, DVC y recarga del modelo | [F5](fases/F5-airflow-dvc.md) | F2 | 7–8 | B | Manuel | ✅ |
| F6 | Pantallas de análisis (Next.js) | [F6](fases/F6-pantallas-analisis.md) | F3, F4, F8 | 8–9 | C | Cris | 🟡 |

Leyenda: ⚪ pendiente · 🟡 en curso · 🔍 en revisión (PR abierto) · ✅ completa (PR aprobado y en main) · 🔴 bloqueada

## Calendario

```
           jue 4   vie 5   sáb 6   dom 7   lun 8   mar 9
A          F0 F1 ─────────────┤ F4 ────────────┤ apoyo
B          F0 F2 ─────────────┤ F3 ───┤ F5 ────┤ apoyo
C          F0 F8 ─────────────────────┤ F6 ────────────┤
                                              ▲ alcance congelado
```

## Líneas de trabajo

Cada línea domina una capa y la defiende; los tres deben poder responder sobre las otras.

| Línea | Fases | Capa | Necesita |
|---|---|---|---|
| **A** | F1 → F4 | Datos geográficos y ruteo; herramientas, MCP y agente | Docker, uv |
| **B** | F2 → F3 → F5 | Modelo de retraso, métricas, optimizador y MLOps (MLflow, DVC, Airflow) | Docker, uv |
| **C** | F8 → F6 | Plataforma web en Next.js (cuentas, alta de empresa, pantallas) | Docker, Node 24, uv para la parte de cuentas en la API |

Ninguna línea requiere Mac. Lo único exclusivo de Manuel es exportar los agregados desde el panel
crudo del proyecto de tráfico (F0, una vez el 4-dic), porque solo él tiene esos datos.

## Hecho en el esqueleto (3–4-dic)

- API FastAPI con empresas, trabajadores (formulario, CSV y generador de prueba), diagnóstico,
  optimizador, escenarios y pronóstico; `/chat` devuelve 501.
- Cobertura por coordenadas y rutas en línea recta mientras no haya OSRM.
- Perfil agregado versionado en `services/api/seed/` (D-15): el compose funciona sin `data/`.
- Optimizador que no mueve a nadie sin ahorro (D-16). UI provisional en Streamlit, Postgres y MLflow.
- Contenedor `herramientas` (DVC, osmium) y `scripts/probar_r2.py` para validar las llaves de R2.
- Export con cortes de entrenamiento y prueba agregados (`--desde`, `--hasta`, `--franja-min`).
- 7 pruebas. `docker compose up --build` probado de punta a punta.
- Repositorio privado con los dos compañeros invitados; D-09 y D-12 tomadas.

## Si el tiempo aprieta (recortar en este orden)

1. PuLP y restricciones de capacidad (F3).
2. Asistente de alta de 3 pasos → formulario de una página (F8).
3. Pulido del mapa (F6).
4. Armónicos y LightGBM en F2 (alcanza crudo vs. suavizado vs. agrupado).
5. Airflow reducido a un DAG de una tarea (backtest + registro en MLflow).
6. Pipeline DVC de 2 etapas → solo `dvc add` de los datos en R2.
7. OSRM, como último recurso: rutas precalculadas + línea recta calibrada.

**No se recortan:** un solo `docker compose up`, diagnóstico y optimizador, registro con aislamiento
entre empresas, `/chat` con validador, MCP en `/mcp` y las comparaciones en MLflow.
