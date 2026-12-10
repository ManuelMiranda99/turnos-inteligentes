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

import pytest


@pytest.fixture(scope="session")
def cliente():
    """Un solo TestClient para todo el proceso de pruebas (F4): el lifespan de MCP
    (StreamableHTTPSessionManager) solo puede correr una vez por instancia; crear un
    segundo cliente al entrar la app otra vez falla al arrancar. La base es la misma
    SQLite de archivo, así que compartir cliente no cambia lo que prueban los tests."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        # F8: crear empresas pide cuenta. El cliente se registra primero y manda su token en cada petición.
        r = c.post("/auth/registro", json={"correo": "pruebas-api@ejemplo.com", "contrasena": "contrasena-segura",
                                           "nombre_organizacion": "Pruebas API"})
        assert r.status_code == 201, r.text
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        yield c
