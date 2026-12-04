import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def test_flujo_completo(cliente):
    assert cliente.get("/salud").json()["estado"] == "ok"
    sede = cliente.get("/empresas/sedes-de-prueba").json()[1]          # Trébol
    emp = cliente.post("/empresas", json=sede).json()
    cliente.post(f"/empresas/{emp['id']}/datos-prueba", params={"n": 40, "semilla": 1})

    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin data/agregados/perfil_retraso.parquet")

    d = cliente.get(f"/empresas/{emp['id']}/diagnostico").json()
    assert d["resumen"]["n_trabajadores"] == 40
    assert d["resumen"]["costo_mes_total_q"] > 0

    opt = cliente.post(f"/empresas/{emp['id']}/optimizar", json={"paso_min": 30}).json()
    assert opt["ahorro_mes_q"] >= 0

    esc = cliente.post(f"/empresas/{emp['id']}/escenarios",
                       json={"nombre": "Todos 2 días en casa", "cambios": [{"dias_teletrabajo": 2}]}).json()
    assert esc["escenario_costo_mes_q"] < esc["base_costo_mes_q"]
