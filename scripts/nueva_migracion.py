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
        from alembic.autogenerate import compare_metadata
        from alembic.migration import MigrationContext
        from alembic.script import ScriptDirectory

        from app import modelos  # noqa: F401
        from app.db import MIGRACIONES, Base, _config_alembic, engine, migrar

        migrar()                                    # base temporal en la última migración
        with engine.connect() as c:
            cambios = compare_metadata(MigrationContext.configure(c, opts={"compare_type": True}), Base.metadata)
        if not cambios:
            engine.dispose()
            sys.exit("modelos.py no tiene cambios respecto de la última migración: no se creó nada.")
        versiones = MIGRACIONES / "versions"
        antes = set(versiones.glob("*.py"))
        actual = ScriptDirectory(str(MIGRACIONES)).get_current_head()
        siguiente = f"{int(actual) + 1:04d}"
        with engine.begin() as conexion:
            command.revision(_config_alembic(conexion), message=mensaje, autogenerate=True, rev_id=siguiente)
        nuevo = next(iter(set(versiones.glob("*.py")) - antes))
        engine.dispose()
    texto = nuevo.read_text(encoding="utf-8")
    sin_default = [linea.strip() for linea in texto.splitlines()
                   if "add_column" in linea and "nullable=False" in linea and "server_default" not in linea]
    if sin_default:
        nuevo.unlink()
        sys.exit("No se creó la migración: hay columnas NOT NULL sin server_default, que fallan en Postgres si la "
                 "tabla ya tiene filas.\nAgrega server_default en modelos.py (p. ej. server_default=\"0\" o "
                 "server_default=sa.false()) y vuelve a correr este comando.\n" + "\n".join(f"  → {x}" for x in sin_default))
    print(f"Migración creada: {nuevo.relative_to(API)}. Revísala antes de hacer commit "
          "(Alembic no detecta todo: renombres, cambios a NOT NULL de columnas con datos).")


if __name__ == "__main__":
    main()
