"""Crea una migración nueva de la base (D-25) a partir de los cambios en services/api/app/modelos.py.

Compara los modelos contra una base SQLite temporal llevada a la última migración, así que no necesita
Postgres ni Docker. Numera las revisiones en orden (0003, 0004, …).

    cd services/api
    uv run python ../../scripts/nueva_migracion.py "agregar usuarios"

Después: revisar el archivo generado en app/migraciones/versions/ (Alembic no detecta todo, p. ej.
renombres), correr las pruebas y hacer commit del archivo junto con el cambio de modelos.py.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

API = Path(__file__).resolve().parents[1] / "services" / "api"
sys.path.insert(0, str(API))


def main() -> None:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        sys.exit('Uso: uv run python ../../scripts/nueva_migracion.py "qué cambia"')
    mensaje = sys.argv[1].strip()
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DATABASE_URL"] = f"sqlite:///{Path(tmp) / 'referencia.db'}"
        from alembic import command
        from alembic.script import ScriptDirectory

        from app.db import MIGRACIONES, _config_alembic, engine, migrar

        migrar()                                    # base temporal en la última migración
        versiones = MIGRACIONES / "versions"
        antes = set(versiones.glob("*.py"))
        actual = ScriptDirectory(str(MIGRACIONES)).get_current_head()
        siguiente = f"{int(actual) + 1:04d}"
        with engine.begin() as conexion:
            command.revision(_config_alembic(conexion), message=mensaje, autogenerate=True, rev_id=siguiente)
        nuevo = next(iter(set(versiones.glob("*.py")) - antes))
        engine.dispose()
    texto = nuevo.read_text(encoding="utf-8")
    if "op." not in texto:
        nuevo.unlink()
        sys.exit("modelos.py no tiene cambios respecto de la última migración: no se creó nada.")
    print(f"Migración creada: {nuevo.relative_to(API)}. Revísala antes de hacer commit.")
    for linea in texto.splitlines():
        if "add_column" in linea and "nullable=False" in linea and "server_default" not in linea:
            print("  OJO: columna NOT NULL sin server_default: falla en Postgres si la tabla ya tiene filas.\n"
                  "  Agrega server_default en modelos.py (p. ej. server_default=\"0\") y vuelve a generarla.\n"
                  f"  → {linea.strip()}")


if __name__ == "__main__":
    main()
