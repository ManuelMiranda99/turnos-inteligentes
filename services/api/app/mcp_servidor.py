"""Servidor MCP dentro de la API (D-09, F4 tarea 2): FastMCP montado en `/mcp`.

Las herramientas son las de `app/herramientas.py` (las mismas que usa el agente); ninguna
escribe en la base. Sin token solo se ven las empresas públicas porque en cada llamada se lee
el encabezado `Authorization: Bearer …` de la petición HTTP (participación 3 de F4; con el token
de una cuenta de F8 también se ven las empresas de ese usuario, ver herramientas.py).

Versión fijada: fastmcp 3.2.0 (ver requirements.txt: 3.3+/4.x exigen starlette>=1, que
obligaría a subir FastAPI fuera del alcance de F4). Verificado contra esa versión:
`http_app(path="/")`, `combine_lifespans` y `get_http_headers(include=…)` en la documentación
de FastMCP (servidores/contexto y dependency-injection).
"""

from __future__ import annotations

from fastmcp import FastMCP

from app import esquemas as E
from app import herramientas as H
from app.db import SessionLocal

mcp = FastMCP(
    name="Turnos Inteligentes",
    instructions="Herramientas de diagnóstico de tráfico para una planilla: costos en horas al "
    "mes, horarios optimizados y escenarios. Ninguna herramienta escribe en la base. "
    "Responde en español y usa solo cifras de estas herramientas.",
)


def _usuario_id() -> int | None:
    """Usuario de la petición MCP según su `Authorization: Bearer …` (None = sin cuenta)."""
    try:
        from fastmcp.server.dependencies import get_http_headers

        encabezados = get_http_headers(include={"authorization"})
    except Exception:            # sin contexto HTTP (p. ej. llamada en memoria en pruebas)
        return None
    auth = encabezados.get("authorization") or encabezados.get("Authorization") or ""
    token = auth.split(" ", 1)[1].strip() if auth.lower().startswith("bearer ") else ""
    usuario_id = H.usuario_id_desde_token(token or None)
    if token and usuario_id is None:      # como el REST: un token inválido no se trata como anónimo
        raise ValueError("Sesión inválida o vencida: vuelve a entrar o quita el token")
    return usuario_id


@mcp.tool
def listar_empresas() -> list[E.EmpresaResumen]:
    """Lista las empresas visibles (sin token, solo las públicas) con id y n.º de trabajadores."""
    with SessionLocal() as db:
        return H.listar_empresas(db, _usuario_id())


@mcp.tool
def diagnostico(empresa_id: int) -> E.DiagnosticoHerramienta:
    """Diagnóstico de una empresa: resumen de horas y costo al mes (D-12) y los 10 trabajadores con más horas."""
    with SessionLocal() as db:
        return H.diagnostico(db, empresa_id, _usuario_id())


@mcp.tool
def optimizar(empresa_id: int, restricciones: list[E.RestriccionCobertura] | None = None,
              usar_teletrabajo: bool = False, cambio_max_min: int | None = None,
              max_por_franja: int | None = None, areas_fijas: list[str] | None = None,
              paso_min: int = 30) -> E.Comparacion:
    """Horario optimizado en horas (D-20/D-23) respetando mínimos por área, cambio máximo, capacidad y teletrabajo pedidos.

    Mínimos por área y `max_por_franja` son de mejor esfuerzo: si no se pueden cumplir sin que alguien empeore,
    el resultado lo dice en `advertencias` (léelas antes de afirmar que se cumplieron)."""
    with SessionLocal() as db:
        return H.optimizar(db, empresa_id, restricciones, usar_teletrabajo, cambio_max_min,
                           max_por_franja, areas_fijas, paso_min, _usuario_id())


@mcp.tool
def simular_escenario(empresa_id: int, cambios: list[E.CambioEscenario] | None = None,
                      nombre: str = "Escenario simulado") -> E.Comparacion:
    """Compara un escenario ¿qué pasa si…? (hora o días de teletrabajo por zona/área) contra la situación actual."""
    with SessionLocal() as db:
        return H.simular_escenario(db, empresa_id, cambios, nombre, _usuario_id())


@mcp.tool
def escenarios_predefinidos() -> list[E.EscenarioPredefinido]:
    """Escenarios predefinidos de la demo: nombre, título, descripción y cambios (para aplicarlos pida aplicar_escenario_predefinido)."""
    return H.escenarios_predefinidos()


@mcp.tool
def aplicar_escenario_predefinido(empresa_id: int, nombre: str) -> E.Comparacion:
    """Aplica un escenario predefinido por su nombre (escalonar_3_turnos, teletrabajo_2_dias, mixco_9, politica_combinada) y lo compara contra hoy."""
    with SessionLocal() as db:
        return H.aplicar_escenario_predefinido(db, empresa_id, nombre, _usuario_id())


@mcp.tool
def consultar_pronostico(corredor_id: str, sentido: str, dow: int, hora: str) -> E.PronosticoHerramienta:
    """Retraso esperado en minutos (medio, p25, p75) en un corredor-sentido, día (0=lunes a 4=viernes) y hora HH:MM."""
    return H.consultar_pronostico(corredor_id, sentido, dow, hora)
