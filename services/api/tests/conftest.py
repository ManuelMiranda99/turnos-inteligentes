import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
os.environ.setdefault("CONFIG_DIR", str(RAIZ / "config"))
os.environ.setdefault("DATA_DIR", str(RAIZ / "data"))
os.environ["DATABASE_URL"] = "sqlite:///./test_turnos.db"
# base limpia en cada corrida (las migraciones se prueban aparte en test_migraciones.py)
Path("test_turnos.db").unlink(missing_ok=True)
os.environ["OSRM_URL"] = ""
os.environ.setdefault("JWT_SECRET", "secreto-solo-para-pruebas-" + "0" * 32)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
