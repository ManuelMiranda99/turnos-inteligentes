"""F4: herramientas MCP, validador de cifras y agente con LLM simulado (sin gastar créditos)."""

import asyncio
import json
import re
from pathlib import Path

import httpx
import pytest

from app import esquemas as E
from app import herramientas as H
from app.agente import agente, validador
from app.db import SessionLocal
from app.mcp_servidor import mcp

RAIZ = Path(__file__).resolve().parents[3]
HERRAMIENTAS_F4 = {"listar_empresas", "diagnostico", "optimizar", "simular_escenario",
                   "escenarios_predefinidos", "consultar_pronostico"}


# El fixture `cliente` vive en conftest.py (alcance de sesión, ver por qué ahí).

def _empresa(cliente, semilla: int, n: int = 40) -> int:
    sede = cliente.get("/empresas/sedes-de-prueba").json()[1]          # Trébol
    emp = cliente.post("/empresas", json=sede).json()
    cliente.post(f"/empresas/{emp['id']}/datos-prueba", params={"n": n, "semilla": semilla})
    return emp["id"]


def _usuario_id(cliente) -> int:
    """Dueño de las empresas que crea `cliente` (F8: sin él, las herramientas no ven una empresa privada)."""
    return cliente.get("/auth/yo").json()["id"]


def test_herramientas_equivalen_al_rest(cliente):
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    eid = _empresa(cliente, semilla=101)
    uid = _usuario_id(cliente)
    with SessionLocal() as db:
        diag = H.diagnostico(db, eid, uid)
        assert diag.resumen.model_dump() == cliente.get(f"/empresas/{eid}/diagnostico").json()["resumen"]
        assert len(diag.top_trabajadores) == 10
        assert diag.top_trabajadores[0].horas_mes >= diag.top_trabajadores[-1].horas_mes
        assert diag.cobertura_pct == pytest.approx(
            100 * diag.resumen.n_con_cobertura / diag.resumen.n_trabajadores)

        cuerpo = {"restricciones": [{"area": "Ventas", "hora": "09:00", "minimo": 0.8}],
                  "cambio_max_min": 120}
        opt_h = H.optimizar(db, eid, restricciones=[E.RestriccionCobertura(**cuerpo["restricciones"][0])],
                            cambio_max_min=120, usuario_id=uid)
        opt_r = cliente.post(f"/empresas/{eid}/optimizar", json=cuerpo).json()
        assert opt_h.model_dump(mode="json") == {**opt_r, "asignacion": opt_r["asignacion"]} or \
            opt_h.ahorro_mes_q == opt_r["ahorro_mes_q"]

        esc_h = H.simular_escenario(db, eid, cambios=[E.CambioEscenario(zona="Mixco", hora_entrada="09:00")],
                                    usuario_id=uid)
        esc_r = cliente.post(f"/empresas/{eid}/escenarios",
                             json={"nombre": "Escenario simulado",
                                   "cambios": [{"zona": "Mixco", "hora_entrada": "09:00"}]}).json()
        assert esc_h.escenario_costo_mes_q == esc_r["escenario_costo_mes_q"]

        pre_h = H.aplicar_escenario_predefinido(db, eid, "mixco_9", uid)
        pre_r = cliente.post(f"/empresas/{eid}/escenarios/mixco_9").json()
        assert pre_h.model_dump(mode="json") == pre_r

        pron_h = H.consultar_pronostico("c1_roosevelt", "entrada", 1, "07:00")
        pron_r = cliente.get("/pronostico", params={"route_id": "c1_roosevelt_entrada", "dow": 1,
                                                    "hora": "07:00"}).json()
        assert pron_h.retraso_medio_s == pytest.approx(pron_r["retraso_s"], abs=0.1)
        assert pron_h.retraso_medio_min == pytest.approx(pron_r["retraso_s"] / 60, abs=0.01)

        assert {e.nombre for e in H.escenarios_predefinidos()} == \
            {e["nombre"] for e in cliente.get("/escenarios-predefinidos").json()}
        assert eid in [e.id for e in H.listar_empresas(db, uid)]
        # D-19: sin cuenta, la empresa privada no existe para las herramientas
        assert eid not in [e.id for e in H.listar_empresas(db)]
        with pytest.raises(ValueError, match="No existe"):
            H.diagnostico(db, eid)


def test_herramientas_validan_zonas_y_areas(cliente):
    eid = _empresa(cliente, semilla=102, n=10)
    uid = _usuario_id(cliente)
    with SessionLocal() as db:
        with pytest.raises(ValueError, match="inválido"):
            H.simular_escenario(db, eid, cambios=[E.CambioEscenario(zona="Zona 99", hora_entrada="09:00")],
                                usuario_id=uid)
        with pytest.raises(ValueError, match="inválido"):
            H.optimizar(db, eid, areas_fijas=["Área Inventada"], usuario_id=uid)
        with pytest.raises(ValueError, match="inválido"):
            H.consultar_pronostico("c9_inventado", "entrada", 1, "07:00")
        with pytest.raises(ValueError, match="No existe"):
            H.diagnostico(db, 999999)


def test_mcp_en_memoria(cliente):
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    # Client(mcp) en memoria no manda token: solo ve la empresa demo pública (F8, D-19)
    with SessionLocal() as db:
        eid = next(e.id for e in H.listar_empresas(db) if e.publica)
    privada = _empresa(cliente, semilla=103, n=5)

    async def correr():
        from fastmcp import Client

        async with Client(mcp) as c:
            nombres = {t.name for t in await c.list_tools()}
            assert HERRAMIENTAS_F4 <= nombres
            empresas = (await c.call_tool("listar_empresas", {})).data
            ids = [e["id"] if isinstance(e, dict) else e.id for e in empresas]
            assert eid in ids and privada not in ids
            diag = (await c.call_tool("diagnostico", {"empresa_id": eid})).data
            costo = diag["resumen"]["costo_mes_total_q"] if isinstance(diag, dict) else diag.resumen.costo_mes_total_q
            assert costo > 0
            pron = (await c.call_tool("consultar_pronostico",
                                      {"corredor_id": "c1_roosevelt", "sentido": "entrada",
                                       "dow": 1, "hora": "07:00"})).data
            medio = pron["retraso_medio_min"] if isinstance(pron, dict) else \
                getattr(pron, "retraso_medio_min", getattr(getattr(pron, "root", pron), "retraso_medio_min", 0))
            assert medio > 0

    asyncio.run(correr())


def _data_sse(texto: str) -> dict:
    for linea in texto.splitlines():
        if linea.startswith("data:"):
            return json.loads(linea[5:])
    return json.loads(texto)


def test_mcp_montado_en_http(cliente):
    """El endpoint /mcp del compose: initialize → tools/list → tools/call por HTTP (sin token)."""
    cabeceras = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    r = cliente.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-03-26", "capabilities": {},
        "clientInfo": {"name": "prueba", "version": "0"}}}, headers=cabeceras)
    assert r.status_code == 200
    cabeceras["Mcp-Session-Id"] = r.headers["mcp-session-id"]
    cliente.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=cabeceras)
    r = cliente.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                     headers=cabeceras)
    nombres = {t["name"] for t in _data_sse(r.text)["result"]["tools"]}
    assert HERRAMIENTAS_F4 <= nombres
    r = cliente.post("/mcp", json={"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                   "params": {"name": "escenarios_predefinidos", "arguments": {}}},
                     headers=cabeceras)
    assert "result" in _data_sse(r.text)


# --- validador ---

def test_validador_formatos_y_redondeo():
    fuentes = [("diagnostico", {"resumen": {"costo_mes_total_q": 12345.6, "horas_mes_total": 1279.54,
                                            "cobertura_pct": 71.04}})]
    ok = validador.validar(
        "Cuesta Q12,345.60 al mes (1,279.5 horas, cobertura 71 %). Sale a las 7:00.", fuentes)
    assert ok.verificada and len(ok.soportadas) == 3
    pct = validador.validar("La cobertura es 71.0 %.", fuentes)       # redondeo ±0.05
    assert pct.verificada
    de_pregunta = validador.validar("Con 80 % adentro a las 9:00 cuesta Q12,346.", fuentes,
                                    ["¿80 % de Ventas adentro a las 9:00?"])
    assert de_pregunta.verificada                                     # 80 % venía en la pregunta


def test_validador_detecta_cifra_inventada():
    fuentes = [("diagnostico", {"resumen": {"costo_mes_total_q": 12345.6,
                                            "costo_mes_total_q_p25": 1, "costo_mes_total_q_p75": 2}})]
    etiquetas = validador.validar("Entre los percentiles 25 y 75: Q12,345.60.", fuentes)
    assert etiquetas.verificada                        # 25/75 son etiquetas del campo p25, no cifras
    mal = validador.validar("Cuesta Q999,999.99 al mes y ahorra 55 %.", fuentes)
    assert not mal.verificada
    assert {c.texto for c in mal.sin_fuente} == {"999,999.99", "55"}


def test_validador_extrae_formatos():
    cifras = validador.extraer_cifras("Q1,234.50 y 12 % y 45 min y 1,200 y 12.3 % a las 07:30")
    assert [(c.valor, c.es_porcentaje) for c in cifras] == [
        (1234.50, False), (12.0, True), (45.0, False), (1200.0, False), (12.3, True)]


# --- agente con LLM simulado ---

def _respuesta_llm(payload: dict, contenido: str, llamadas: list | None = None):
    mensaje = {"role": "assistant", "content": contenido, "tool_calls": llamadas or []}
    if not llamadas:
        mensaje.pop("tool_calls")
    return httpx.Response(200, json={"choices": [{"message": mensaje}],
                                     "usage": {"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.0001}})


def _cliente_falso(guion) -> httpx.Client:
    turno = {"i": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        i = turno["i"]
        turno["i"] += 1
        return guion[i](json.loads(request.content))

    return httpx.Client(transport=httpx.MockTransport(handler), base_url="https://falso.test")


def test_agente_con_llm_simulado_verificado(cliente):
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    eid = _empresa(cliente, semilla=104)
    uid = _usuario_id(cliente)
    with SessionLocal() as db:
        diag = H.diagnostico(db, eid, uid)
        costo, horas = diag.resumen.costo_mes_total_q, diag.resumen.horas_mes_total

    def paso1(payload):
        assert payload["tools"] and payload["messages"][0]["role"] == "system"
        return _respuesta_llm(payload, "", llamadas=[{
            "id": "llamada-1", "type": "function",
            "function": {"name": "diagnostico", "arguments": json.dumps({"empresa_id": 999999})}}])

    def paso2(payload):
        assert payload["messages"][-1]["role"] == "tool"       # vio el resultado de la herramienta
        return _respuesta_llm(payload, f"Cuesta Q{costo:,.2f} al mes ({horas:,.1f} horas).")

    with SessionLocal() as db:
        salida = agente.responder(
            db, E.ChatIn(empresa_id=eid, mensaje="¿Cuánto cuesta el tráfico?"), uid,
            cliente_http=_cliente_falso([paso1, paso2]))
    assert salida.verificada
    assert salida.herramientas_usadas == ["diagnostico"]
    assert salida.restricciones_interpretadas.startswith("Entendí:")
    assert salida.cifras and {c.herramienta for c in salida.cifras} == {"diagnostico"}
    assert salida.costo_usd == pytest.approx(0.0002)


def test_agente_serializa_herramientas_que_devuelven_lista(cliente):
    """Regresión de la corrida real: listar_empresas/escenarios_predefinidos devuelven listas
    y al serializarlas para el LLM no deben convertirse en un error."""
    vistos = {}

    def paso1(payload):
        return _respuesta_llm(payload, "", llamadas=[{
            "id": "e1", "type": "function",
            "function": {"name": "escenarios_predefinidos", "arguments": "{}"}}])

    def paso2(payload):
        vistos["tool"] = payload["messages"][-1]
        return _respuesta_llm(payload, "El escenario escalonar_3_turnos está disponible.")

    eid = _empresa(cliente, semilla=108, n=5)
    with SessionLocal() as db:
        salida = agente.responder(db, E.ChatIn(empresa_id=eid, mensaje="¿Qué escenarios hay?"),
                                  cliente_http=_cliente_falso([paso1, paso2]))
    contenido = json.loads(vistos["tool"]["content"])
    assert "error" not in vistos["tool"]["content"]
    assert {e["nombre"] for e in contenido} == {"escalonar_3_turnos", "teletrabajo_2_dias",
                                                "mixco_9", "politica_combinada"}
    assert salida.verificada and salida.herramientas_usadas == ["escenarios_predefinidos"]


def test_agente_marca_no_verificado_si_inventa(cliente):
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    eid = _empresa(cliente, semilla=105)

    def paso_diag(payload):
        return _respuesta_llm(payload, "", llamadas=[{
            "id": "d1", "type": "function",
            "function": {"name": "diagnostico", "arguments": json.dumps({"empresa_id": eid})}}])

    def inventa(payload):
        return _respuesta_llm(payload, "Cuesta Q888,888.88 al mes, créeme.")

    with SessionLocal() as db:
        salida = agente.responder(
            db, E.ChatIn(empresa_id=eid, mensaje="¿Cuánto cuesta?"), _usuario_id(cliente),
            cliente_http=_cliente_falso([paso_diag, inventa, inventa]))
    assert not salida.verificada          # ni el reintento corrigió la cifra inventada


def test_chat_sin_llave_503_y_cache(cliente, monkeypatch):
    from app import config as cfg

    monkeypatch.setattr(cfg, "OPENROUTER_API_KEY", "")
    eid = _empresa(cliente, semilla=106, n=10)
    r = cliente.post("/chat", json={"empresa_id": eid, "mensaje": "¿Cuánto cuesta el tráfico en Marte?"})
    assert r.status_code == 503 and "OPENROUTER_API_KEY" in r.json()["detail"]

    cache = RAIZ / "evaluacion" / "cache_ejemplos.json"
    if not cache.exists():
        pytest.skip("sin caché de ejemplos generada")
    ejemplos = json.loads(cache.read_text(encoding="utf-8"))
    # la caché es de la empresa demo pública que crea la API al arrancar (F8: Trébol, 200, semilla 42)
    condicion = ejemplos[0]["condicion"]
    demo = next(e for e in cliente.get("/empresas").json() if e["publica"])
    assert demo["nombre"].startswith(condicion["nombre_empresa"])
    assert demo["n_trabajadores"] == condicion["n_trabajadores"]
    r = cliente.post("/chat", json={"empresa_id": demo["id"], "mensaje": ejemplos[0]["pregunta"]})
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["verificada"] and cuerpo["modelo"].startswith("cache-ejemplos")
    assert cuerpo["costo_usd"] == 0 and cuerpo["cifras"]

    # una copia privada con el mismo nombre y planilla no usa la caché (las cifras no son suyas)
    copia = cliente.post("/empresas", json={"nombre": condicion["nombre_empresa"],
                                            "lat": 14.61, "lon": -90.53}).json()
    cliente.post(f"/empresas/{copia['id']}/datos-prueba",
                 params={"n": condicion["n_trabajadores"], "semilla": 42})
    r = cliente.post("/chat", json={"empresa_id": copia["id"], "mensaje": ejemplos[0]["pregunta"]})
    assert r.status_code == 503


def test_chat_con_agente_simulado(cliente, monkeypatch):
    from app.routers import chat as chat_router

    def falso(db, datos, usuario_id=None):
        return E.ChatOut(respuesta="Respuesta de prueba", verificada=True, modelo="falso",
                         latencia_ms=1.0, costo_usd=0.0,
                         restricciones_interpretadas="Entendí: diagnóstico de la situación actual")

    monkeypatch.setattr(chat_router.agente, "responder", falso)
    monkeypatch.setattr("app.config.OPENROUTER_API_KEY", "sk-falsa")
    eid = _empresa(cliente, semilla=107, n=5)
    r = cliente.post("/chat", json={"empresa_id": eid, "mensaje": "hola"})
    assert r.status_code == 200 and r.json()["respuesta"] == "Respuesta de prueba"
    assert re.search(r"verificada", r.text)


def test_copia_cache_web_igual():
    """La web (F6) sirve una copia de la caché de F4: si se regenera una, hay que copiar la otra."""
    original = RAIZ / "evaluacion" / "cache_ejemplos.json"
    copia = RAIZ / "services" / "web" / "src" / "lib" / "agente" / "ejemplos-f4.json"
    if not (original.exists() and copia.exists()):
        pytest.skip("sin caché de ejemplos o sin la web en este checkout")
    assert json.loads(copia.read_text(encoding="utf-8")) == json.loads(original.read_text(encoding="utf-8")), \
        "ejemplos-f4.json desfasado: cp evaluacion/cache_ejemplos.json services/web/src/lib/agente/ejemplos-f4.json"


def test_validador_no_pega_fuente_casual_a_enteros_triviales():
    """'3 turnos' viene del nombre del escenario: no debe quedar 'verificado' contra un 3 % cualquiera."""
    fuentes = [("escenarios_predefinidos", [{"nombre": "escalonar_3_turnos",
                                             "descripcion": "Escalonar en 3 turnos (7:00, 7:30, 8:30)"}]),
               ("diagnostico", {"top_trabajadores": [{"porcentaje_costo_del_total": 3.0}],
                                "resumen": {"costo_mes_total_q": 1234.5}})]
    r = validador.validar("Con escalonar en 3 turnos cuesta Q1,234.50.", fuentes)
    assert r.verificada
    assert [c.campo for c in r.soportadas] == ["resumen.costo_mes_total_q"]


def test_chat_empresa_ajena_404_sin_llamar_al_llm(cliente, monkeypatch):
    from app.routers import chat as chat_router

    llamadas = []
    monkeypatch.setattr(chat_router.agente, "responder", lambda *a, **k: llamadas.append(1))
    monkeypatch.setattr("app.config.OPENROUTER_API_KEY", "sk-falsa")
    eid = _empresa(cliente, semilla=109, n=5)
    token = cliente.headers.pop("Authorization")
    try:
        assert cliente.post("/chat", json={"empresa_id": eid, "mensaje": "hola"}).status_code == 404
        assert cliente.post("/chat", json={"empresa_id": 999999, "mensaje": "hola"},
                            headers={"Authorization": token}).status_code == 404
        assert cliente.post("/chat", json={"empresa_id": eid, "mensaje": "hola"},
                            headers={"Authorization": "Bearer basura"}).status_code == 401
    finally:
        cliente.headers["Authorization"] = token
    assert llamadas == []


def test_errores_legibles_de_las_herramientas(cliente):
    from app.dominio.tiempo import a_min

    for mala in ["abc", "07:60", "24:00", "07:00:00", "7", "", "٠٧:٠٠"]:
        with pytest.raises(ValueError, match="Hora inválida"):
            a_min(mala)
    assert a_min("7:05") == 425
    assert cliente.get("/pronostico", params={"route_id": "c1_roosevelt_entrada", "dow": 1, "hora": "abc"}).status_code in (422, 503)
    eid, uid = _empresa(cliente, semilla=111, n=5), _usuario_id(cliente)
    with SessionLocal() as db:
        with pytest.raises(ValueError) as e:
            H.optimizar(db, eid, paso_min=7, usuario_id=uid)
        assert "paso_min" in str(e.value) and "pydantic" not in str(e.value)
        with pytest.raises(ValueError, match="escenario predefinido inválido"):
            H.aplicar_escenario_predefinido(db, eid, "no_existe", uid)


def test_escenario_vacio_o_que_no_aplica_avisa(cliente):
    if not cliente.get("/salud").json()["pronostico_disponible"]:
        pytest.skip("sin pronóstico")
    eid = _empresa(cliente, semilla=112, n=20)
    vacio = cliente.post(f"/empresas/{eid}/escenarios", json={"nombre": "x", "cambios": []}).json()
    assert any("no tiene cambios" in a for a in vacio["advertencias"])
    nadie = cliente.post(f"/empresas/{eid}/escenarios",
                         json={"nombre": "x", "cambios": [{"zona": "Atlantida", "hora_entrada": "09:00"}]}).json()
    assert any("no aplica a nadie" in a for a in nadie["advertencias"])
    opt = cliente.post(f"/empresas/{eid}/optimizar", json={"areas_fijas": ["Marketing"]}).json()
    assert any("«Marketing» no existe" in a for a in opt["advertencias"])
    assert cliente.post(f"/empresas/{eid}/escenarios/MIXCO_9").status_code == 200
