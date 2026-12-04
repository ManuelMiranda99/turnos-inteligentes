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


def test_salud_y_rango_del_campeon(cliente):
    salud = cliente.get("/salud").json()
    if not salud["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    assert salud["fuente_pronostico"].startswith("modelo")          # F2: el campeón tiene prioridad
    r = cliente.get("/pronostico", params={"route_id": "c1_roosevelt_entrada", "dow": 1, "hora": "07:00"}).json()
    assert r["fuente"].startswith("modelo") and r["p25_s"] <= r["retraso_s"] <= r["p75_s"]

    emp = cliente.post("/empresas", json=cliente.get("/empresas/sedes-de-prueba").json()[1]).json()
    cliente.post(f"/empresas/{emp['id']}/datos-prueba", params={"n": 40, "semilla": 2})
    res = cliente.get(f"/empresas/{emp['id']}/diagnostico").json()["resumen"]
    assert res["horas_mes_total_p25"] <= res["horas_mes_total"] <= res["horas_mes_total_p75"]
    assert res["costo_mes_total_q_p25"] <= res["costo_mes_total_q"] <= res["costo_mes_total_q_p75"]
    opt = cliente.post(f"/empresas/{emp['id']}/optimizar", json={"paso_min": 30}).json()
    assert opt["ahorro_horas_mes_p25"] is not None and opt["ahorro_mes_q_p75"] is not None
