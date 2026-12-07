"""Agente de horarios (F4, tarea 4): traduce la frase de RRHH a herramientas y redacta.

Cliente compatible con OpenAI contra OpenRouter (`httpx`, sin dependencia nueva: las
herramientas ya están en `app/herramientas.py`). Es el **Plan B de la propia F4** (tabla de
riesgos): el agente ejecuta `herramientas.py` directo en vez de cargarlas por MCP con
`langchain-mcp-adapters`, para no acoplar `/chat` a una petición HTTP a sí misma
(`http://localhost:8000/mcp`) ni a una librería cuyas APIs cambian entre versiones. El MCP
queda completo para clientes externos (Inspector, Claude Desktop); ver D-27.

Flujo: el LLM pide herramientas → se ejecutan → el resultado vuelve como mensaje `tool` →
el LLM redacta → el validador comprueba cada cifra contra las salidas; si alguna no tiene
fuente, se reintenta una vez y, si sigue, se responde con `verificada=false`.
"""

from __future__ import annotations

import json
import time
from functools import lru_cache
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from app import config as cfg
from app import esquemas as E
from app import herramientas as H
from app.agente import validador

BASE_URL = "https://openrouter.ai/api/v1"
MODELO_POR_DEFECTO = "anthropic/claude-haiku-5.5"   # D-21: ganador de la evaluación en MLflow (F4)
MAX_RONDAS = 5

_PROMPT = Path(__file__).with_name("prompt.md")


@lru_cache(maxsize=1)
def _prompt_sistema() -> str:
    return _PROMPT.read_text(encoding="utf-8")


# Esquemas de función para el LLM (nombres = herramientas de F4). El `empresa_id` que pase el
# modelo se ignora: rige el de la conversación (no puede saltar de empresa).
HERRAMIENTAS_LLM = [
    {"type": "function", "function": {"name": "listar_empresas",
     "description": "Lista las empresas visibles con su id y número de trabajadores.",
     "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "diagnostico",
     "description": "Diagnóstico actual de una empresa: horas y costo al mes, cobertura y los 10 trabajadores con más horas.",
     "parameters": {"type": "object", "properties": {
         "empresa_id": {"type": "integer", "description": "Id de la empresa"}},
        "required": ["empresa_id"]}}},
    {"type": "function", "function": {"name": "optimizar",
     "description": "Propone horarios que minimizan las horas de tráfico respetando restricciones (mínimos de presencia por área, cambio máximo, capacidad por franja, áreas fijas, teletrabajo).",
     "parameters": {"type": "object", "properties": {
         "empresa_id": {"type": "integer"},
         "restricciones": {"type": "array", "items": {"type": "object", "properties": {
             "area": {"type": "string"}, "hora": {"type": "string", "description": "HH:MM"},
             "minimo": {"type": "number", "description": "fracción 0-1 que debe haber entrado a esa hora"}},
             "required": ["hora", "minimo"]}},
         "usar_teletrabajo": {"type": "boolean"},
         "cambio_max_min": {"type": "integer"},
         "max_por_franja": {"type": "integer"},
         "areas_fijas": {"type": "array", "items": {"type": "string"}},
         "paso_min": {"type": "integer"}},
        "required": ["empresa_id"]}}},
    {"type": "function", "function": {"name": "simular_escenario",
     "description": "Compara un escenario ¿qué pasa si…? (cambios de hora o teletrabajo por zona/área) contra hoy.",
     "parameters": {"type": "object", "properties": {
         "empresa_id": {"type": "integer"},
         "nombre": {"type": "string"},
         "cambios": {"type": "array", "items": {"type": "object", "properties": {
             "zona": {"type": "string"}, "area": {"type": "string"},
             "hora_entrada": {"type": "string", "description": "HH:MM"},
             "dias_teletrabajo": {"type": "integer"},
             "solo_si_puede_teletrabajar": {"type": "boolean"}}}}},
        "required": ["empresa_id"]}}},
    {"type": "function", "function": {"name": "escenarios_predefinidos",
     "description": "Lista los escenarios predefinidos de la demo con su nombre, título y descripción.",
     "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "aplicar_escenario_predefinido",
     "description": "Aplica un escenario predefinido por su nombre y lo compara contra hoy.",
     "parameters": {"type": "object", "properties": {
         "empresa_id": {"type": "integer"},
         "nombre": {"type": "string", "description": "p. ej. escalonar_3_turnos, teletrabajo_2_dias, mixco_9, politica_combinada"}},
        "required": ["empresa_id", "nombre"]}}},
    {"type": "function", "function": {"name": "consultar_pronostico",
     "description": "Retraso esperado (medio, p25 y p75 en minutos) en un corredor-sentido, día y hora. Corredores: c1_roosevelt, c2_ces, c3_aguilar_batres, c4_petapa, c5_ca9_norte. Día 0=lunes a 4=viernes.",
     "parameters": {"type": "object", "properties": {
         "corredor_id": {"type": "string"}, "sentido": {"type": "string", "enum": ["entrada", "salida"]},
         "dow": {"type": "integer"}, "hora": {"type": "string", "description": "HH:MM"}},
        "required": ["corredor_id", "sentido", "dow", "hora"]}}},
]

_CON_EMPRESA = {"diagnostico", "optimizar", "simular_escenario", "aplicar_escenario_predefinido"}


def _ejecutar(db: Session, nombre: str, argumentos: dict, empresa_id: int,
              usuario_id: int | None) -> object:
    """Ejecuta una herramienta pedida por el LLM y devuelve su salida (schema Pydantic)."""
    a = dict(argumentos or {})
    if nombre in _CON_EMPRESA:
        a["empresa_id"] = empresa_id            # rige la empresa de la conversación
        a["usuario_id"] = usuario_id
    if nombre == "listar_empresas":
        return H.listar_empresas(db, usuario_id)
    if nombre == "diagnostico":
        return H.diagnostico(db, a["empresa_id"], usuario_id)
    if nombre == "optimizar":
        return H.optimizar(
            db, a["empresa_id"],
            restricciones=[E.RestriccionCobertura(**r) for r in a.get("restricciones") or []],
            usar_teletrabajo=bool(a.get("usar_teletrabajo", False)),
            cambio_max_min=a.get("cambio_max_min"), max_por_franja=a.get("max_por_franja"),
            areas_fijas=a.get("areas_fijas") or [], paso_min=a.get("paso_min") or 30,
            usuario_id=usuario_id)
    if nombre == "simular_escenario":
        return H.simular_escenario(
            db, a["empresa_id"],
            cambios=[E.CambioEscenario(**c) for c in a.get("cambios") or []],
            nombre=a.get("nombre") or "Escenario simulado", usuario_id=usuario_id)
    if nombre == "escenarios_predefinidos":
        return H.escenarios_predefinidos()
    if nombre == "aplicar_escenario_predefinido":
        return H.aplicar_escenario_predefinido(db, a["empresa_id"], a["nombre"], usuario_id)
    if nombre == "consultar_pronostico":
        return H.consultar_pronostico(a["corredor_id"], a["sentido"], int(a["dow"]), a["hora"])
    raise ValueError(f"Herramienta desconocida: {nombre}.")


def _a_json(salida: object) -> object:
    """Salida de herramienta → JSON serializable (hay herramientas que devuelven listas)."""
    if hasattr(salida, "model_dump"):
        return salida.model_dump(mode="json")
    if isinstance(salida, list):
        return [_a_json(s) for s in salida]
    return salida


def _restricciones_interpretadas(llamadas: list[tuple[str, dict]]) -> str:
    """'Entendí: …' construido desde los argumentos reales de las herramientas (no del LLM)."""
    partes: list[str] = []
    for nombre, a in llamadas:
        if nombre == "diagnostico":
            partes.append("diagnóstico de la situación actual")
        elif nombre == "optimizar":
            for r in a.get("restricciones") or []:
                pct = round(100 * float(r.get("minimo", 0)))
                partes.append(f"{r.get('area') or 'toda la empresa'} mínimo {pct} % adentro a las {r.get('hora')}")
            if a.get("usar_teletrabajo"):
                partes.append("teletrabajo al máximo permitido")
            if a.get("cambio_max_min"):
                partes.append(f"nadie se mueve más de {a['cambio_max_min']} min")
            if a.get("max_por_franja"):
                partes.append(f"máx. {a['max_por_franja']} personas por hora de entrada")
            for area in a.get("areas_fijas") or []:
                partes.append(f"{area} conserva su horario")
            if not any(p.startswith(("toda", "teletrabajo", "nadie", "máx")) for p in partes):
                partes.append("horario optimizado sin restricciones extra")
        elif nombre == "simular_escenario":
            for c in a.get("cambios") or []:
                grupo = c.get("zona") or c.get("area") or "toda la empresa"
                if c.get("hora_entrada"):
                    partes.append(f"{grupo} entra a las {c['hora_entrada']}")
                if c.get("dias_teletrabajo") is not None:
                    partes.append(f"{grupo} con {c['dias_teletrabajo']} días de teletrabajo")
        elif nombre == "aplicar_escenario_predefinido":
            partes.append(f"escenario predefinido {a.get('nombre')}")
        elif nombre == "consultar_pronostico":
            partes.append(f"pronóstico de {a.get('corredor_id')} {a.get('sentido')} día {a.get('dow')} a las {a.get('hora')}")
    return "Entendí: " + "; ".join(partes) if partes else ""


@lru_cache(maxsize=32)
def _precios(modelo: str, api_key: str) -> tuple[float, float] | None:
    """Precio por token (prompt, completion) según OpenRouter; None si no se pudo saber."""
    try:
        r = httpx.get(f"{BASE_URL}/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=10)
        r.raise_for_status()
        for m in r.json().get("data", []):
            if m.get("id") == modelo:
                p = m.get("pricing") or {}
                return float(p["prompt"]), float(p["completion"])
    except Exception:
        return None
    return None


def _costo_de_uso(uso: dict, modelo: str, api_key: str, buscar_precios: bool) -> float | None:
    if uso.get("cost") is not None:
        return float(uso["cost"])
    if not buscar_precios:
        return None
    precios = _precios(modelo, api_key)
    if precios is None:
        return None
    return (uso.get("prompt_tokens", 0) or 0) * precios[0] + (uso.get("completion_tokens", 0) or 0) * precios[1]


def responder(db: Session, datos: E.ChatIn, usuario_id: int | None = None, *,
              modelo: str | None = None, api_key: str | None = None,
              cliente_http: httpx.Client | None = None) -> E.ChatOut:
    """Una conversación completa: herramientas → redacción → validación (con un reintento)."""
    inicio = time.perf_counter()
    modelo = modelo or cfg.OPENROUTER_MODEL or MODELO_POR_DEFECTO
    api_key = cfg.OPENROUTER_API_KEY if api_key is None else api_key
    if not api_key and cliente_http is None:
        raise RuntimeError("Falta OPENROUTER_API_KEY: define tu propia llave (ver .env.example).")
    sistema = (_prompt_sistema()
               + f"\nLa empresa de esta conversación tiene id={datos.empresa_id}; usa siempre ese id.")
    mensajes: list[dict] = [{"role": "system", "content": sistema}]
    for turno in datos.historial:
        rol = {"usuario": "user", "user": "user", "asistente": "assistant", "assistant": "assistant"}.get(turno.rol)
        if rol:
            mensajes.append({"role": rol, "content": turno.contenido})
    mensajes.append({"role": "user", "content": datos.mensaje})

    fuentes: list[tuple[str, object]] = []
    llamadas: list[tuple[str, dict]] = []
    costo_total: float | None = 0.0
    propio = cliente_http is None
    cliente = cliente_http or httpx.Client(
        base_url=BASE_URL, timeout=120,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})

    def un_turno() -> str | None:
        """Una llamada al LLM; si pide herramientas las ejecuta y devuelve None (seguir)."""
        nonlocal costo_total
        r = cliente.post("/chat/completions", json={
            "model": modelo, "messages": mensajes, "tools": HERRAMIENTAS_LLM,
            "tool_choice": "auto", "temperature": 0})
        r.raise_for_status()
        data = r.json()
        parcial = _costo_de_uso(data.get("usage") or {}, modelo, api_key, buscar_precios=propio)
        costo_total = None if (costo_total is None or parcial is None) else costo_total + parcial
        mensaje = data["choices"][0]["message"]
        tool_calls = mensaje.get("tool_calls") or []
        if not tool_calls:
            return (mensaje.get("content") or "").strip()
        mensajes.append(mensaje)
        for llamada in tool_calls:
            funcion = llamada.get("function") or {}
            nombre = funcion.get("name", "")
            crudo = funcion.get("arguments") or {}
            try:
                argumentos = crudo if isinstance(crudo, dict) else json.loads(crudo)
            except json.JSONDecodeError:
                argumentos = {}
            llamadas.append((nombre, argumentos))
            try:
                salida = _ejecutar(db, nombre, argumentos, datos.empresa_id, usuario_id)
                fuentes.append((nombre, salida))
                contenido = json.dumps(_a_json(salida), ensure_ascii=False)
            except Exception as err:      # el LLM ve el error y corrige; no se inventa salida
                contenido = json.dumps({"error": str(err)}, ensure_ascii=False)
            mensajes.append({"role": "tool", "tool_call_id": llamada.get("id", ""),
                             "content": contenido})
        return None

    try:
        respuesta = ""
        for _ in range(MAX_RONDAS):
            respuesta = un_turno() or ""
            if respuesta:
                break
        restricciones = _restricciones_interpretadas(llamadas)
        validacion = validador.validar(respuesta, fuentes, [datos.mensaje, restricciones])
        if respuesta and not validacion.verificada:          # reintento único (tarea 5.5)
            malas = ", ".join(c.texto for c in validacion.sin_fuente)
            mensajes.append({"role": "user", "content":
                f"Corrige tu respuesta: estas cifras no salen de ninguna herramienta ({malas}). "
                "Escribe solo cifras que estén en las salidas de las herramientas, o quita las demás. "
                "Escribe la respuesta corregida completa, sin mencionar la corrección anterior."})
            for _ in range(3):
                corregida = un_turno() or ""
                if corregida:
                    respuesta = corregida
                    break
            validacion = validador.validar(respuesta, fuentes, [datos.mensaje, restricciones])
    finally:
        if propio:
            cliente.close()
    return E.ChatOut(
        respuesta=respuesta,
        restricciones_interpretadas=restricciones,
        cifras=[E.Cifra(valor=s.valor, herramienta=s.herramienta, campo=s.campo)
                for s in validacion.soportadas],
        verificada=validacion.verificada,
        modelo=modelo,
        latencia_ms=round((time.perf_counter() - inicio) * 1000, 1),
        costo_usd=round(costo_total, 6) if costo_total is not None else None,
        herramientas_usadas=[nombre for nombre, _ in llamadas],
    )
