import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
os.environ.setdefault("CONFIG_DIR", str(RAIZ / "config"))
os.environ.setdefault("DATA_DIR", str(RAIZ / "data"))
os.environ["DATABASE_URL"] = "sqlite:///./test_turnos.db"
# base limpia en cada corrida: sin migraciones (D-06), una base vieja no tiene las columnas nuevas
Path("test_turnos.db").unlink(missing_ok=True)
os.environ["OSRM_URL"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
