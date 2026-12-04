"""Estado de una línea de trabajo: qué fase toca, qué falta y en qué rama/PR está.

    uv run python scripts/estado_fase.py A        (o: python scripts/estado_fase.py A)

Lee la tabla "Estado" de docs/PLAN.md y la sección "Progreso" / "Terminado cuando" de cada fase.
Solo usa la biblioteca estándar (y `git`/`gh` si están instalados), así que corre igual en
Windows, Mac y Linux. Lo usa la skill `/fase` (.claude/skills/fase/SKILL.md).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PLAN = RAIZ / "docs" / "PLAN.md"
COMPLETA, REVISION = "✅", "🔍"


def sh(*cmd: str) -> str:
    if not shutil.which(cmd[0]):
        return ""
    r = subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip() if r.returncode == 0 else ""


def tabla_estado() -> list[dict]:
    texto = PLAN.read_text(encoding="utf-8")
    bloque = texto.split("## Estado", 1)[1].split("Leyenda", 1)[0]
    filas = [l for l in bloque.splitlines() if re.match(r"^\| F\d ", l)]
    claves = ["fase", "nombre", "archivo", "depende", "fechas", "linea", "dueno", "estado"]
    salida = []
    for f in filas:
        celdas = [c.strip() for c in f.strip().strip("|").split("|")]
        d = dict(zip(claves, celdas))
        m = re.search(r"\((fases/[^)]+)\)", d["archivo"])
        d["ruta"] = RAIZ / "docs" / m.group(1) if m else None
        salida.append(d)
    return salida


def casillas(texto: str, seccion: str) -> list[tuple[bool, str]]:
    if f"## {seccion}" not in texto:
        return []
    cuerpo = texto.split(f"## {seccion}", 1)[1].split("\n## ", 1)[0]
    return [(m.group(1).lower() == "x", m.group(2).strip())
            for m in re.finditer(r"^- \[( |x|X)\] (.+)$", cuerpo, re.M)]


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1].upper() not in {"A", "B", "C"}:
        sys.exit("Uso: python scripts/estado_fase.py <A|B|C>")
    linea = sys.argv[1].upper()
    tabla = tabla_estado()
    por_fase = {f["fase"]: f for f in tabla}
    mias = [f for f in tabla if f["linea"] == linea]
    actual = next((f for f in mias if COMPLETA not in f["estado"]), None)

    print(f"Línea {linea}: " + " → ".join(f"{f['fase']} {f['estado']}" for f in mias))
    if actual is None:
        print("Todas las fases de la línea están completas.")
        return

    fase = actual["fase"]
    rama = "f" + actual["ruta"].stem.lower()[1:] if actual["ruta"] else f"{fase.lower()}"
    print(f"\nFase actual: {fase} · {actual['nombre']} · fechas {actual['fechas']} · estado {actual['estado']}")
    print(f"Archivo: {actual['ruta'].relative_to(RAIZ).as_posix()}")
    print(f"Rama esperada: {rama}")

    deps = [d.strip() for d in actual["depende"].split(",") if re.match(r"F\d", d.strip())]
    pendientes = [f"{d} {por_fase[d]['estado']}" for d in deps if d in por_fase and COMPLETA not in por_fase[d]["estado"]]
    print("Dependencias: " + (", ".join(deps) or "ninguna")
          + (f"  ⚠ sin completar: {', '.join(pendientes)}" if pendientes else "  (todas completas)"))

    texto = actual["ruta"].read_text(encoding="utf-8")
    for seccion in ("Progreso", "Terminado cuando"):
        items = casillas(texto, seccion)
        hechas = sum(h for h, _ in items)
        print(f"\n{seccion}: {hechas}/{len(items)}")
        for h, t in items:
            print(f"  [{'x' if h else ' '}] {t}")

    print("\nGit:")
    print(f"  rama actual: {sh('git', 'branch', '--show-current') or '?'}")
    locales = sh("git", "branch", "--list", f"{rama}*", "--format=%(refname:short)")
    remotas = sh("git", "branch", "-r", "--list", f"origin/{rama}*", "--format=%(refname:short)")
    print(f"  rama local: {locales or 'no existe'} · remota: {remotas or 'no existe'}")
    if locales:
        base = sh("git", "merge-base", "origin/main", locales.splitlines()[0])
        log = sh("git", "log", "--oneline", f"{base}..{locales.splitlines()[0]}") if base else ""
        print("  commits de la rama sobre main:\n" + ("\n".join("    " + l for l in log.splitlines()) or "    (ninguno)"))
    prs = sh("gh", "pr", "list", "--state", "all", "--search", f"head:{rama}", "--json", "number,state,title,url,reviewDecision")
    lista = json.loads(prs or "[]")
    for pr in lista:
        print(f"  PR #{pr['number']} [{pr['state']}{' · ' + pr['reviewDecision'] if pr.get('reviewDecision') else ''}] {pr['title']} {pr['url']}")
    if not lista:
        print("  PR: ninguno" + ("" if prs else " (o gh no está instalado/autenticado)"))


if __name__ == "__main__":
    main()
