# Instrucciones para agentes (Codex, Claude Code y otros)

Turnos Inteligentes: plataforma B2B que estima cuánto le cuesta el tráfico de Ciudad de Guatemala a la
planilla de una empresa y propone horarios escalonados o teletrabajo. Proyecto del hackathon de
Product Development (Universidad Galileo), entrega el 11-dic-2026. Equipo de 3; Manuel revisa los PRs.

## Antes de trabajar

- El plan está en `docs/PLAN.md` y cada fase en `docs/fases/F?-*.md`. Cada integrante tiene una línea
  (A, B o C) con sus fases. Para trabajar una fase usa la skill **fase**
  (`.agents/skills/fase/SKILL.md`; en Claude Code `/fase <letra>`, en Codex `$fase <letra>`).
- Estado rápido de una línea: `uv run python scripts/estado_fase.py <A|B|C>`.
- Decisiones vigentes: `docs/decisiones.md`. No cambies una sin decirlo en el PR y preguntar.
- Cómo se entrenan y corren los modelos sin datos crudos: `docs/modelos.md`.

## Reglas

- **Git:** nunca commit ni push a `main` (está protegida). Una rama por fase con el nombre de su archivo
  (`f2-perfil-retraso`). PR a `main` con la plantilla `.github/pull_request_template.md`; nunca hacer
  merge ni aprobar PRs.
- **Secretos:** nunca subir `.env`, llaves (OpenRouter, R2) ni `.dvc/config.local`. Cada integrante usa
  su propia llave de OpenRouter.
- **Datos:** nunca subir a git ni a R2 datos crudos de Google ni series por día (D-03): solo agregados
  con n ≥ 3. Los datos van por DVC (`data/**/*.parquet` está ignorado). Nunca llamar APIs de Google (D-02):
  ruteo con OSRM/OpenStreetMap.
- **Multiplataforma:** el equipo usa Windows, Mac y Linux. Comandos con `uv run …`, `npm …` y
  `docker compose …`; DVC y osmium en el contenedor `herramientas`
  (`docker compose --profile herramientas run --rm herramientas <cmd>`). Nada de `brew`, `open`,
  `.venv/bin/…`, `sed -i ''` ni rutas absolutas de una máquina.
- **Alcance:** solo tareas de la fase en la que trabajas; lo demás va como "fuera de alcance" en el PR.
- **Pruebas:** no borrar, saltar ni debilitar pruebas para que pasen. Si ya fallaban, decirlo en el PR.
- **Base de datos (D-25):** todo cambio en `services/api/app/modelos.py` va con su migración de Alembic
  (`scripts/nueva_migracion.py`). Nunca pedir `docker compose down -v` para aplicar un cambio de esquema:
  la API migra sola al arrancar.
- Idioma: código con nombres en español (como el resto del repo); documentos y PRs en español.

## Comandos

| Qué | Comando |
|---|---|
| Levantar todo | `docker compose up --build` (API :8000, UI :8501 → web :3000 en F8, MLflow :5000) |
| Pruebas de la API | `cd services/api` → `uv run python -m pytest -q` |
| Web (F8/F6) | `cd services/web` → `npm run lint` y `npm run build` |
| Bajar datos | `docker compose --profile herramientas run --rm herramientas dvc pull` |
| Validar compose | `docker compose config --quiet` |
| Nueva migración de la base | `cd services/api` → `uv run python ../../scripts/nueva_migracion.py "qué cambia"` |

## Codex

- Si el sandbox bloquea la red, Docker o `gh`, pide al usuario que apruebe el comando o que lo corra él;
  no busques rodeos (por ejemplo, no reemplaces una prueba con Docker por una sin él sin decirlo).
- `gh` debe estar autenticado (`gh auth status`) para abrir el PR; si no, deja la rama subida y explica
  al usuario cómo abrirlo.
