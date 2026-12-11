import pytest

from app.main import app

# El fixture `cliente` vive en conftest.py (alcance de sesión): la app solo puede
# arrancar una vez por proceso por el lifespan de MCP (F4). Desde F8 se registra
# primero y manda su token en cada petición.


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
    # el rango del ahorro va ordenado y contiene la estimación central (también en los escenarios)
    for comp in [opt] + [cliente.post(f"/empresas/{emp['id']}/escenarios/{e['nombre']}").json()
                         for e in cliente.get("/escenarios-predefinidos").json()]:
        assert comp["ahorro_horas_mes_p25"] <= comp["ahorro_horas_mes"] <= comp["ahorro_horas_mes_p75"], comp["nombre"]
        assert comp["ahorro_mes_q_p25"] <= comp["ahorro_mes_q"] <= comp["ahorro_mes_q_p75"], comp["nombre"]


def test_teletrabajo_linea_base_y_ahorro_separado(cliente):
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    emp = cliente.post("/empresas", json=cliente.get("/empresas/sedes-de-prueba").json()[1]).json()
    cliente.post(f"/empresas/{emp['id']}/datos-prueba", params={"n": 40, "semilla": 3})
    trabajadores = cliente.get(f"/empresas/{emp['id']}/trabajadores").json()
    con_base = [t for t in trabajadores if t["dias_teletrabajo_actuales"] > 0]
    assert con_base, "el generador debe dar alguna línea base con teletrabajo"

    d = cliente.get(f"/empresas/{emp['id']}/diagnostico").json()
    filas = {f["trabajador_id"]: f for f in d["trabajadores"]}
    for t in con_base:                                   # la línea base usa los días que ya teletrabaja
        f = filas[t["id"]]
        assert f["dias_teletrabajo"] == t["dias_teletrabajo_actuales"]
        assert f["horas_mes"] is None or len(f["dias_en_casa"]) == t["dias_teletrabajo_actuales"]
    assert d["resumen"]["colchon_medio_min"] is not None and d["resumen"]["horas_viaje_mes_total"] > 0
    cubiertos = [f["colchon_min"] for f in d["trabajadores"]
                 if f["cobertura"] != "sin_cobertura" and f["colchon_min"] is not None]
    assert abs(d["resumen"]["colchon_medio_min"] - sum(cubiertos) / len(cubiertos)) < 0.01   # sin diluir con ceros

    c = cliente.post(f"/empresas/{emp['id']}/optimizar", json={"usar_teletrabajo": True}).json()
    assert c["ahorro_horas_mes"] >= 0                     # nunca más horas que la base
    assert c["ahorro_por_teletrabajo_horas"] >= 0 and c["horas_viaje_evitadas_mes"] > 0
    assert abs(c["ahorro_por_escalonar_horas"] + c["ahorro_por_teletrabajo_horas"] - c["ahorro_horas_mes"]) <= 0.2

    solo_hora = cliente.post(f"/empresas/{emp['id']}/optimizar", json={}).json()
    assert solo_hora["ahorro_por_teletrabajo_horas"] == 0 and solo_hora["horas_viaje_evitadas_mes"] == 0


def test_restricciones_y_equidad(cliente):
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    emp = cliente.post("/empresas", json=cliente.get("/empresas/sedes-de-prueba").json()[1]).json()
    cliente.post(f"/empresas/{emp['id']}/datos-prueba", params={"n": 40, "semilla": 4})
    trabajadores = {t["id"]: t for t in cliente.get(f"/empresas/{emp['id']}/trabajadores").json()}
    c = cliente.post(f"/empresas/{emp['id']}/optimizar",
                     json={"cambio_max_min": 30, "max_por_franja": 15, "areas_fijas": ["Ventas"]}).json()
    assert c["escenario_horas_mes"] <= c["base_horas_mes"]
    for tid, a in c["asignacion"].items():
        t = trabajadores[int(tid)]
        if t["area"] == "Ventas":
            assert a["hora_entrada"] == t["hora_entrada"]
        assert abs(_min(a["hora_entrada"]) - _min(t["hora_entrada"])) <= 30
    eq = c["equidad"]
    assert len(eq["por_cuartil_salario"]) == 4 and sum(g["n"] for g in eq["por_cuartil_salario"]) == 40
    assert sum(g["n"] for g in eq["por_zona"]) == 40
    assert isinstance(eq["concentrado_en_cuartil_alto"], bool)
    # F6: ahorro por persona en la asignación; suma el ahorro total y nadie empeora
    ahorros = [a["ahorro_horas_mes"] for a in c["asignacion"].values()]
    assert all(x >= -0.01 for x in ahorros)
    assert abs(sum(ahorros) - c["ahorro_horas_mes"]) <= 0.5
    assert abs(sum(g["ahorro_horas_mes"] for g in eq["por_cuartil_salario"]) - sum(ahorros)) <= 0.5


def _min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def test_escenarios_predefinidos(cliente):
    lista = cliente.get("/escenarios-predefinidos").json()
    nombres = [e["nombre"] for e in lista]
    assert nombres == ["escalonar_3_turnos", "teletrabajo_2_dias", "mixco_9", "politica_combinada"]
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    emp = cliente.post("/empresas", json=cliente.get("/empresas/sedes-de-prueba").json()[1]).json()
    cliente.post(f"/empresas/{emp['id']}/datos-prueba", params={"n": 40, "semilla": 5})
    trabajadores = {t["id"]: t for t in cliente.get(f"/empresas/{emp['id']}/trabajadores").json()}

    turnos = cliente.post(f"/empresas/{emp['id']}/escenarios/escalonar_3_turnos").json()
    assert {a["hora_entrada"] for a in turnos["asignacion"].values()} <= {"07:00", "07:30", "08:30"}

    tele = cliente.post(f"/empresas/{emp['id']}/escenarios/teletrabajo_2_dias").json()
    for tid, a in tele["asignacion"].items():
        t = trabajadores[int(tid)]
        esperado = max(2, t["dias_teletrabajo_actuales"]) if t["puede_teletrabajar"] else t["dias_teletrabajo_actuales"]
        assert a["dias_teletrabajo"] == esperado
    assert tele["ahorro_por_escalonar_horas"] == 0 and tele["ahorro_por_teletrabajo_horas"] > 0

    mixco = cliente.post(f"/empresas/{emp['id']}/escenarios/mixco_9").json()
    for tid, a in mixco["asignacion"].items():
        t = trabajadores[int(tid)]
        assert a["hora_entrada"] == ("09:00" if t["zona"] == "Mixco" else t["hora_entrada"])

    combinada = cliente.post(f"/empresas/{emp['id']}/escenarios/politica_combinada").json()
    assert combinada["nombre"] == "Política combinada"
    assert not any("Ventas" in a for a in combinada["advertencias"])     # turnos ≤ 08:30: Ventas adentro a las 9
    assert cliente.post(f"/empresas/{emp['id']}/escenarios/no_existe").status_code == 404


def test_rendimiento_optimizar_500(cliente):
    """F3, tarea 6: /optimizar con 500 trabajadores y rutas en caché en menos de 5 s (medido: ~1.5 s)."""
    import time

    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    emp = cliente.post("/empresas", json=cliente.get("/empresas/sedes-de-prueba").json()[1]).json()
    cliente.post(f"/empresas/{emp['id']}/datos-prueba", params={"n": 500, "semilla": 6})
    cuerpo = {"paso_min": 10, "usar_teletrabajo": True, "max_por_franja": 60, "cambio_max_min": 60,
              "restricciones": [{"area": "Ventas", "hora": "08:00", "minimo": 0.8}]}
    cliente.post(f"/empresas/{emp['id']}/optimizar", json=cuerpo)              # llena la caché de rutas
    inicio = time.perf_counter()
    r = cliente.post(f"/empresas/{emp['id']}/optimizar", json=cuerpo)
    assert r.status_code == 200 and time.perf_counter() - inicio < 5


def test_contrato_congelado():
    """F3, tarea 7: el contrato publicado (docs/openapi.json) es el que sirve la API. Si esta prueba falla,
    cambiaste el contrato: solo con acuerdo de los tres (A, B y C) y regenerando el archivo (ver README)."""
    import json
    from pathlib import Path

    publicado = json.loads((Path(__file__).resolve().parents[3] / "docs" / "openapi.json").read_text("utf-8"))
    assert publicado == json.loads(json.dumps(app.openapi()))


def test_recarga_el_modelo_sin_reiniciar(cliente, tmp_path, monkeypatch):
    """F5: si el DAG publica otro parquet, la API lo toma sin reiniciarse y /salud cambia de versión."""
    import os

    import pandas as pd

    from app.dominio import pronostico

    base = pd.read_parquet(pronostico.SEMILLA_DIR / "pronostico_modelo.parquet")
    (tmp_path / "agregados").mkdir()
    destino = tmp_path / "agregados" / "pronostico_modelo.parquet"
    monkeypatch.setattr(pronostico, "DATA_DIR", tmp_path)
    monkeypatch.setattr(pronostico, "RECARGA_S", 0)
    consulta = {"route_id": "c1_roosevelt_entrada", "dow": 1, "hora": "07:00"}
    try:
        base.to_parquet(destino, index=False)
        pronostico.recargar()
        antes = cliente.get("/salud").json()
        assert antes["fuente_pronostico"] == "modelo" and len(antes["version"]) == 12 and antes["cargado_en"]
        retraso_antes = cliente.get("/pronostico", params=consulta).json()["retraso_s"]

        nuevo = base.assign(retraso_s=base.retraso_s + 60, p75_s=base.p75_s + 60)
        nuevo.to_parquet(destino, index=False)
        st = destino.stat()
        os.utime(destino, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))   # mtime distinto seguro

        despues = cliente.get("/salud").json()
        assert despues["version"] != antes["version"]
        assert cliente.get("/pronostico", params=consulta).json()["retraso_s"] == pytest.approx(retraso_antes + 60)

        destino.write_bytes(b"a medio escribir")            # lectura fallida: sigue con el modelo anterior
        os.utime(destino, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))
        assert cliente.get("/salud").json()["version"] == despues["version"]
    finally:
        monkeypatch.undo()
        pronostico.recargar()


def test_teletrabajo_solo_a_quien_ahorra_y_respeta_areas_fijas(cliente):
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    emp = cliente.post("/empresas", json=cliente.get("/empresas/sedes-de-prueba").json()[1]).json()
    cliente.post(f"/empresas/{emp['id']}/datos-prueba", params={"n": 60, "semilla": 5})
    base = {t["id"]: t for t in cliente.get(f"/empresas/{emp['id']}/trabajadores").json()}
    opt = cliente.post(f"/empresas/{emp['id']}/optimizar",
                       json={"usar_teletrabajo": True, "areas_fijas": ["Ventas"]}).json()
    for tid, a in opt["asignacion"].items():
        t = base[int(tid)]
        if a["dias_teletrabajo"] > t["dias_teletrabajo_actuales"] or a["hora_entrada"] != t["hora_entrada"]:
            assert a["ahorro_horas_mes"] >= 0.5 - 1e-6, (tid, a)       # D-23: solo cambia quien ahorra ≥ 30 min
        assert a["ahorro_horas_mes"] >= -1e-6                         # nadie empeora
        if t["area"] == "Ventas":
            assert (a["hora_entrada"], a["dias_teletrabajo"]) == (t["hora_entrada"], t["dias_teletrabajo_actuales"])


def test_escenario_avisa_si_alguien_pierde(cliente):
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    emp = cliente.post("/empresas", json=cliente.get("/empresas/sedes-de-prueba").json()[1]).json()
    cliente.post(f"/empresas/{emp['id']}/datos-prueba", params={"n": 80, "semilla": 3})
    for e in cliente.get("/escenarios-predefinidos").json():
        c = cliente.post(f"/empresas/{emp['id']}/escenarios/{e['nombre']}").json()
        pierden = sum(a["ahorro_horas_mes"] < -0.05 for a in c["asignacion"].values())
        assert (pierden > 0) == any("pierde" in a for a in c["advertencias"]), e["nombre"]
