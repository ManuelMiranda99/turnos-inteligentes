---
name: fase
description: Trabajar la fase actual de una línea de trabajo de Turnos Inteligentes (A, B o C). Revisa el estado del proyecto, retoma donde se quedó la línea, implementa las tareas pendientes de la fase, corre las pruebas automatizadas, marca casillas, actualiza los documentos y abre o actualiza el pull request para que Manuel lo revise. Usar cuando alguien escribe /fase A, /fase B o /fase C, o pide "seguir con mi fase" o "trabajar en mi línea".
argument-hint: <A|B|C>
---

Línea pedida: `$ARGUMENTS`.

Lee completo `.agents/skills/fase/SKILL.md` y síguelo paso a paso con esa letra. Es la fuente única de
esta skill, compartida con Codex; no la dupliques aquí. Reglas generales del repo: `AGENTS.md`.
