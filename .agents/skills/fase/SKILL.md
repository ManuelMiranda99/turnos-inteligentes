---
name: fase
description: Trabajar la fase actual de una línea de trabajo de Turnos Inteligentes (A, B o C). Revisa el estado del proyecto, retoma donde se quedó la línea, implementa las tareas pendientes de la fase, corre las pruebas automatizadas, marca casillas, actualiza los documentos y abre o actualiza el pull request para que Manuel lo revise. Usar cuando alguien pide trabajar su fase o su línea (A, B o C), p. ej. "/fase B", "$fase B" o "sigue con mi fase, línea B".
---

# fase — trabajar la fase actual de una línea

Fuente única de esta skill para **Claude Code** (`/fase B`, vía `.claude/skills/fase/SKILL.md`) y
**Codex** (`$fase B` o "usa la skill fase con la línea B"; la descubre en `.agents/skills/`).
Las reglas generales del repo están en `AGENTS.md`.

Argumento: la letra de la línea (`A`, `B` o `C`) que dio el usuario. Si falta o no es una de esas tres,
pregunta cuál es y no sigas. Las líneas y sus fases están en la tabla "Estado" de `docs/PLAN.md`
(columna "Línea").

Escribe todo al usuario en español. Al terminar cada paso, di en una línea qué encontraste o hiciste.

## Reglas que no se rompen

- **Nunca** hacer commit ni push a `main`, ni merge de un PR, ni aprobarlo. Manuel revisa y hace merge.
- **Nunca** subir `.env`, llaves, `node_modules`, `.venv`, `*.parquet` de `data/`, ni datos crudos de
  Google (D-03). Los datos van por DVC.
- Respetar las decisiones de `docs/decisiones.md`. Si una tarea obliga a cambiar una decisión, no la
  cambies en silencio: escribe la propuesta en el PR y pregunta al usuario.
- Solo trabajar en tareas **de la fase actual de esta línea**. Si algo necesario pertenece a otra fase,
  anótalo en el PR como "fuera de alcance" en vez de hacerlo.
- Comandos que funcionen en Windows, Mac y Linux: `uv run …`, `npm …`, `docker compose …`, y para DVC u
  osmium el contenedor `herramientas` (`docker compose --profile herramientas run --rm herramientas <cmd>`).
  Nada de `brew`, `open`, rutas `.venv/bin/…` ni `sed -i ''`.
- No cambiar el contrato de la API (`docs/openapi.json`) después de que F3 lo congele, salvo que el
  usuario confirme que lo acordaron los tres.

## Paso 1 · Estado actual

1. `git fetch origin --prune` y `git status`. Si hay cambios sin commit que no son de esta fase, detente
   y pregunta qué hacer con ellos (no los borres ni los guardes en stash sin permiso).
2. Corre `uv run python scripts/estado_fase.py <LETRA>` (si no hay uv: `python scripts/estado_fase.py <LETRA>`).
   Te dice la fase actual, sus dependencias, casillas de "Progreso" y "Terminado cuando", la rama
   esperada y si ya hay PR.
3. Lee completo el archivo de la fase (`docs/fases/F?-*.md`), `docs/decisiones.md` y lo que la sección
   "Antes de empezar" de la fase pida leer.
4. Si la fase está en 🔍 (PR abierto) y el PR tiene comentarios de Manuel sin resolver
   (`gh pr view <n> --comments` y `gh api repos/{owner}/{repo}/pulls/<n>/comments`), **lo primero es
   atender esos comentarios**.
5. Si el PR de la fase ya se hizo merge y todas las casillas de "Terminado cuando" están marcadas, la fase
   está completa: márcala ✅ en `docs/PLAN.md` (en la rama de la siguiente fase) y pasa a la siguiente
   fase de la línea.
6. Dependencias sin ✅: no bloquean todo. Identifica qué tareas se pueden hacer sin ellas (el archivo de la
   fase suele decirlo, p. ej. "se puede empezar con el contrato actual") y empieza por esas. Díselo al usuario.

Resume al usuario: fase, tareas hechas, tareas pendientes y por cuál vas a empezar.

## Paso 2 · Rama

- Rama = nombre del archivo de la fase en minúsculas (`F2-perfil-retraso.md` → `f2-perfil-retraso`).
- Si existe en remoto: `git switch <rama>` y `git pull --rebase`; luego trae `main` con
  `git merge origin/main` (sin reescribir historia publicada).
- Si no existe: `git switch -c <rama> origin/main`.
- Si es el primer commit de la fase, cambia su estado a 🟡 en la tabla de `docs/PLAN.md` y pon el nombre
  del usuario en "Dueño" si está vacío (pregúntale cómo quiere aparecer).

## Paso 3 · Trabajar

Toma la primera tarea sin marcar de "Progreso" (o la que esté "en curso"). Para cada tarea:

1. Relee su sección en el archivo de la fase; implementa lo que pide, en los archivos que nombra.
2. Escribe o actualiza las pruebas que la sección "Pruebas" de la fase pide para esa tarea.
3. Corre las pruebas (Paso 4). No marques la tarea si fallan.
4. Marca la casilla en "Progreso" (`- [x]`). Si quedó a medias: `- [ ] … (en curso: qué falta)`.
5. Commit pequeño por tarea, mensaje en español en imperativo: `F2: imputar franjas faltantes (tarea 2)`.

Antes de cada decisión de diseño que la fase no resuelva, pregunta al usuario en vez de asumir.
Si la tarea requiere algo que solo puede hacer una persona (crear una cuenta, llaves, exportar desde el
panel crudo que solo tiene Manuel), detente en esa tarea, explica qué hace falta y sigue con otra.

Trabaja hasta terminar la fase o hasta que el usuario lo pida; en sesiones largas, haz push y actualiza
el PR después de cada 2–3 tareas para que Manuel vea el avance.

## Paso 4 · Pruebas automatizadas

Corre siempre las que apliquen a lo que tocaste, y todas antes de abrir o actualizar el PR:

| Si tocaste | Comando |
|---|---|
| `services/api/**`, `config/**`, `scripts/**` | `cd services/api` → `uv run python -m pytest -q` |
| `services/api/app/modelos.py` | Antes de las pruebas: `cd services/api` → `uv run python ../../scripts/nueva_migracion.py "qué cambia"` y revisar el archivo nuevo (D-25) |
| `services/web/**` | `cd services/web` → `npm run lint` y `npm run build` |
| `docker-compose.yml`, algún `Dockerfile` | `docker compose config --quiet` y `docker compose up -d --build` → `http://localhost:8000/salud` responde `"estado":"ok"` → `docker compose down` |
| `dvc.yaml`, `params.yaml` | `docker compose --profile herramientas run --rm herramientas dvc repro --dry` |
| `services/airflow/**` | Que el DAG importe sin errores (`python -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" <dag>`) y, si Airflow está en el compose, `airflow dags list-import-errors` |

Si las pruebas que existían ya fallaban antes de tus cambios, dilo en el PR; no las borres ni las
desactives para que pasen.

## Paso 5 · Documentos

Antes de abrir o actualizar el PR:

- Archivo de la fase: casillas de "Progreso" y de "Terminado cuando" que ya se cumplen.
- `docs/PLAN.md`: estado de la fase (🟡 mientras falten casillas de "Terminado cuando"; 🔍 cuando estén
  todas y el PR esté listo para revisión). Nunca ✅: eso pasa después del merge (Paso 1.5).
- `docs/decisiones.md`: decisiones que la fase pidió tomar (D-04, D-14, D-21…) o nuevas, con fecha.
- `docs/limitaciones.md`: limitaciones nuevas **del modelo o de los datos** (no de la plataforma web).
- `docs/defensa.md`: completar la respuesta de las preguntas cuya columna "Se completa en" sea esta fase.
- README si cambió cómo se corre algo.

## Paso 6 · Pull request

1. `git push -u origin <rama>`.
2. Si no hay PR abierto para la rama: `gh pr create --base main --head <rama>` con el título
   `F<n>: <nombre de la fase>` y el cuerpo según `.github/pull_request_template.md`. Si ya hay, actualiza
   la descripción con `gh pr edit <n> --body-file …` y deja un comentario con lo nuevo desde la última revisión.
3. Si todas las casillas de "Terminado cuando" están marcadas, pide la revisión:
   `gh pr edit <n> --add-reviewer ManuelMiranda99` (CODEOWNERS ya lo asigna, esto lo refuerza).
   Si no, deja el PR como borrador (`gh pr ready <n> --undo` o crearlo con `--draft`).
4. Muestra al usuario el enlace del PR y un resumen: qué se hizo, qué pruebas corrieron y con qué
   resultado, qué falta y qué necesita de otra persona.
