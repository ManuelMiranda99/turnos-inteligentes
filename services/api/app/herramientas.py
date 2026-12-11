"""Herramientas del agente y del servidor MCP (F4): funciones puras sobre `servicio.py`.

Una sola definición para los dos consumidores (el agente en `/chat` y cualquier cliente MCP
en `/mcp`, D-09). **Ninguna herramienta escribe en la base.** Cada salida ya trae porcentajes,
promedios y diferencias calculados: el LLM no hace aritmética, solo redacta.

Zonas y áreas se validan contra el catálogo (`config/zonas.yaml`) y contra los datos de la
empresa, aceptando la grafía sin mayúsculas ni tildes: el LLM no puede inventar "Zona 99".

Visibilidad (tarea 3 de F4, coordinada con F8, D-19): sin token solo se ven empresas públicas y
con token, además las del usuario; una empresa ajena responde "No existe", como el REST.
`usuario_id_desde_token` lee el Bearer con `app.seguridad.usuario_desde_token` de F8.
"""

from __future__ import annotations

import unicodedata

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import esquemas as E
from app import servicio
from app.config import cargar_yaml
from app.dominio import pronostico
from app.dominio.cobertura import corredores
from app.dominio.tiempo import a_min
from app.modelos import Empresa


def usuario_id_desde_token(token: str | None) -> int | None:
    """ID de usuario según el Bearer token, o None si no hay sesión válida.

    Punto de coordinación con F8: si existe `app.seguridad` y expone `usuario_desde_token`,
    se usa esa misma validación; antes de F8 no hay cuentas y el resultado es None.
    """
    if not token:
        return None
    try:
        import app.seguridad as seguridad
    except ModuleNotFoundError:
        return None
    funcion = getattr(seguridad, "usuario_desde_token", None) or getattr(seguridad, "decodificar_token", None)
    if funcion is None:
        return None
    try:
        resultado = funcion(token)
    except Exception:
        return None
    if isinstance(resultado, int):
        return resultado
    return getattr(resultado, "id", None)


def _visible(empresa: Empresa, usuario_id: int | None) -> bool:
    publica = getattr(empresa, "publica", None)
    if publica is None:      # pre-F8: el modelo todavía no distingue pública/privada
        return True
    if publica:
        return True
    duenio = getattr(empresa, "usuario_id", None)
    return usuario_id is not None and duenio == usuario_id


def exigir_visible(db: Session, empresa_id: int, usuario_id: int | None) -> Empresa:
    try:
        empresa = servicio.obtener_empresa(db, empresa_id)
    except HTTPException as err:
        raise ValueError(err.detail) from err
    if not _visible(empresa, usuario_id):
        # mismo mensaje que "no existe": no revelar que la empresa existe (criterio F8)
        raise ValueError(f"No existe la empresa {empresa_id}")
    return empresa


def _sin_tildes(valor: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", valor) if not unicodedata.combining(c)).lower().strip()


def _canonico(valor: str, validas: list[str], campo: str) -> str:
    """Grafía canónica de `valor` entre las válidas, sin distinguir mayúsculas ni tildes."""
    if valor in validas:
        return valor
    buscado = _sin_tildes(valor)
    for valida in validas:
        if _sin_tildes(valida) == buscado:
            return valida
    raise ValueError(f"{campo} inválido: '{valor}'. Valores válidos: {', '.join(validas)}.")


def _zonas_validas() -> list[str]:
    return [z["nombre"] for z in cargar_yaml("zonas.yaml")["zonas"]]


def _areas_validas(empresa: Empresa) -> list[str]:
    return sorted({t.area for t in empresa.trabajadores})


def _empresa_out(e: Empresa) -> E.EmpresaResumen:
    return E.EmpresaResumen(id=e.id, nombre=e.nombre, n_trabajadores=len(e.trabajadores),
                            publica=getattr(e, "publica", None))


def listar_empresas(db: Session, usuario_id: int | None = None) -> list[E.EmpresaResumen]:
    """Lista las empresas visibles (sin token, solo las públicas; ver docstring del módulo)."""
    empresas = db.scalars(select(Empresa).order_by(Empresa.id)).all()
    return [_empresa_out(e) for e in empresas if _visible(e, usuario_id)]


def diagnostico(db: Session, empresa_id: int, usuario_id: int | None = None) -> E.DiagnosticoHerramienta:
    """Diagnóstico de la empresa: resumen D-12 y los 10 trabajadores con más horas de tráfico."""
    exigir_visible(db, empresa_id, usuario_id)
    d = servicio.diagnostico(db, empresa_id)
    r = d.resumen
    con_horas = sorted((f for f in d.trabajadores if f.horas_mes is not None),
                       key=lambda f: f.horas_mes or 0, reverse=True)[:10]
    top = [
        E.TopTrabajador(
            trabajador_id=f.trabajador_id, codigo=f.codigo, zona=f.zona, area=f.area,
            hora_entrada=f.hora_entrada, horas_mes=f.horas_mes, costo_mes_q=f.costo_mes_q,
            colchon_min=f.colchon_min, cobertura=f.cobertura,
            porcentaje_horas_del_total=round(100 * (f.horas_mes or 0) / r.horas_mes_total, 2)
            if r.horas_mes_total else None,
            porcentaje_costo_del_total=round(100 * (f.costo_mes_q or 0) / r.costo_mes_total_q, 2)
            if r.costo_mes_total_q else None,
        )
        for f in con_horas
    ]
    return E.DiagnosticoHerramienta(
        resumen=r,
        cobertura_pct=round(100 * r.n_con_cobertura / r.n_trabajadores, 2) if r.n_trabajadores else 0.0,
        n_sin_cobertura=r.n_trabajadores - r.n_con_cobertura,
        top_trabajadores=top,
    )


def optimizar(db: Session, empresa_id: int, restricciones: list[E.RestriccionCobertura] | None = None,
              usar_teletrabajo: bool = False, cambio_max_min: int | None = None,
              max_por_franja: int | None = None, areas_fijas: list[str] | None = None,
              paso_min: int = 30, usuario_id: int | None = None) -> E.Comparacion:
    """Horario optimizado (objetivo en horas, D-20/D-23) con restricciones pedidas por RRHH."""
    empresa = exigir_visible(db, empresa_id, usuario_id)
    areas = _areas_validas(empresa)
    datos_restricciones = []
    for re_ in restricciones or []:
        datos_restricciones.append(E.RestriccionCobertura(
            area=_canonico(re_.area, areas, "área") if re_.area else None,
            hora=re_.hora, minimo=re_.minimo))
    try:
        datos = E.OptimizarIn(
            paso_min=paso_min, usar_teletrabajo=usar_teletrabajo, restricciones=datos_restricciones,
            cambio_max_min=cambio_max_min, max_por_franja=max_por_franja,
            areas_fijas=[_canonico(a, areas, "área") for a in areas_fijas or []])
    except ValidationError as e:      # sin la traza de pydantic ni su URL: un mensaje que el agente pueda leer
        raise ValueError("; ".join(f"{'.'.join(map(str, x['loc']))}: {servicio.mensaje_validacion(x)}"
                                   for x in e.errors())) from None
    return servicio.optimizar_empresa(db, empresa_id, datos)


def simular_escenario(db: Session, empresa_id: int, cambios: list[E.CambioEscenario] | None = None,
                      nombre: str = "Escenario simulado",
                      usuario_id: int | None = None) -> E.Comparacion:
    """Compara un escenario "¿qué pasa si…?" (cambios por zona/área) contra la situación actual."""
    empresa = exigir_visible(db, empresa_id, usuario_id)
    zonas, areas = _zonas_validas(), _areas_validas(empresa)
    datos_cambios = []
    for c in cambios or []:
        datos_cambios.append(E.CambioEscenario(
            zona=_canonico(c.zona, zonas, "zona") if c.zona else None,
            area=_canonico(c.area, areas, "área") if c.area else None,
            hora_entrada=c.hora_entrada, dias_teletrabajo=c.dias_teletrabajo,
            solo_si_puede_teletrabajar=c.solo_si_puede_teletrabajar))
    return servicio.escenario(db, empresa_id, E.EscenarioIn(nombre=nombre, cambios=datos_cambios))


def escenarios_predefinidos() -> list[E.EscenarioPredefinido]:
    """Escenarios con nombre de la demo (config/escenarios_demo.yaml): nombre, título y cambios."""
    return servicio.escenarios_predefinidos()


def aplicar_escenario_predefinido(db: Session, empresa_id: int, nombre: str,
                                  usuario_id: int | None = None) -> E.Comparacion:
    """Aplica un escenario predefinido por su `nombre` y lo compara contra la situación actual."""
    exigir_visible(db, empresa_id, usuario_id)
    nombre = _canonico(nombre, [e.nombre for e in servicio.escenarios_predefinidos()], "escenario predefinido")
    return servicio.escenario_predefinido(db, empresa_id, nombre)


def consultar_pronostico(corredor_id: str, sentido: str, dow: int, hora: str) -> E.PronosticoHerramienta:
    """Retraso esperado (medio, p25 y p75, ya en minutos) en un corredor-sentido, día y hora."""
    por_id = {c.id: c.nombre for c in corredores()}
    corredor_id = _canonico(corredor_id, sorted(por_id), "corredor")
    sentido = _canonico(sentido, ["entrada", "salida"], "sentido")
    if not 0 <= dow <= 4:
        raise ValueError("día inválido: solo lunes a viernes (dow 0=lunes … 4=viernes).")
    if not pronostico.disponible():
        raise ValueError("Pronóstico no disponible (ver README).")
    r = pronostico.retraso(f"{corredor_id}_{sentido}", dow, a_min(hora))
    if r is None:
        raise ValueError("Sin dato para esa combinación (solo lun-vie 05:00-20:50).")
    medio, p25, p75 = r
    return E.PronosticoHerramienta(
        corredor_id=corredor_id, corredor_nombre=por_id[corredor_id], sentido=sentido,
        dow=dow, hora=hora,
        retraso_medio_min=round(medio / 60, 2), p25_min=round(p25 / 60, 2), p75_min=round(p75 / 60, 2),
        retraso_medio_s=round(medio, 1), p25_s=round(p25, 1), p75_s=round(p75, 1),
        fuente=pronostico.fuente())
