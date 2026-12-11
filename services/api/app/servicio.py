"""Une la base de datos con el dominio: diagnóstico, optimización y escenarios de una empresa."""

from __future__ import annotations

import csv
import io
import random
import unicodedata

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import esquemas as E
from app.config import cargar_yaml
from app.dominio import pronostico
from app.dominio.costo import ParametrosCosto
from app.dominio.diagnostico import Viaje, evaluar, preparar_viaje
from app.dominio.generador import generar_trabajadores, punto_en_zona
from app.dominio.optimizador import TrabajadorOpt, optimizar
from app.dominio.tiempo import a_min
from app.modelos import Empresa, Trabajador, Usuario


def obtener_empresa(db: Session, empresa_id: int) -> Empresa:
    """Sin control de acceso: los endpoints llaman antes a `empresa_visible` (F8)."""
    empresa = db.get(Empresa, empresa_id)
    if empresa is None:
        raise HTTPException(404, f"No existe la empresa {empresa_id}")
    return empresa


def empresa_visible(db: Session, empresa_id: int, usuario: Usuario | None, escribir: bool = False) -> Empresa:
    """Única regla de acceso a una empresa (F8, D-19). La usan todos los endpoints con `empresa_id`.

    - Pública (demo): cualquiera la lee; nadie la modifica (401 sin cuenta, 403 con cuenta).
    - Privada: solo su dueño. Sin acceso → 404, igual que si no existiera (no revela que existe)."""
    empresa = db.get(Empresa, empresa_id)
    if empresa is not None and empresa.publica:
        if not escribir:
            return empresa
        if usuario is None:
            raise HTTPException(401, "Inicia sesión para modificar empresas", headers={"WWW-Authenticate": "Bearer"})
        raise HTTPException(403, "La empresa de demostración no se puede modificar")
    if empresa is None or usuario is None or empresa.usuario_id != usuario.id:
        if escribir and usuario is None:
            raise HTTPException(401, "Inicia sesión para modificar empresas", headers={"WWW-Authenticate": "Bearer"})
        raise HTTPException(404, f"No existe la empresa {empresa_id}")
    return empresa


# Empresa demo pública (F8): la sede elegida en F1 (mayor costo con ≥40 % de cobertura, docs/cobertura.md) y
# la misma plantilla que config/rutas_demo.json (200 trabajadores, semilla 42), así usa las rutas en caché.
SEDE_DEMO = "Ficticia Trébol"
N_DEMO = 200
SEMILLA_DEMO = 42


def asegurar_empresa_demo(db: Session) -> Empresa:
    """Crea la empresa demo pública (sin dueño) si no existe. La llama la API al arrancar."""
    existente = db.scalar(select(Empresa).where(Empresa.publica.is_(True)).order_by(Empresa.id).limit(1))
    if existente is not None:
        return existente
    sede = next(s for s in cargar_yaml("empresas_prueba.yaml")["empresas"] if s["nombre"] == SEDE_DEMO)
    demo = Empresa(nombre=f"{SEDE_DEMO} (demo)", lat=sede["lat"], lon=sede["lon"], publica=True, usuario_id=None)
    demo.trabajadores = [Trabajador(**d) for d in generar_trabajadores(N_DEMO, SEMILLA_DEMO)]
    db.add(demo)
    db.commit()
    return demo


def _exigir_pronostico() -> None:
    if not pronostico.disponible():
        raise HTTPException(503, "Pronóstico no disponible: falta data/agregados/perfil_retraso.parquet (ver README).")


def _viajes(empresa: Empresa) -> dict[int, Viaje]:
    sede = (empresa.lat, empresa.lon)
    return {t.id: preparar_viaje((t.lat, t.lon), sede) for t in empresa.trabajadores}


def _base(t: Trabajador) -> tuple[str, int]:
    """Situación actual de un trabajador: su hora y los días que ya teletrabaja (F3)."""
    return t.hora_entrada, t.dias_teletrabajo_actuales or 0


def _tramos(tramos) -> list[E.TramoOut]:
    return [E.TramoOut(route_id=t.route_id, fraccion=t.fraccion) for t in tramos]


def diagnostico(db: Session, empresa_id: int, horarios: dict[int, tuple[str, int]] | None = None) -> E.Diagnostico:
    """`horarios` permite evaluar una asignación distinta: {trabajador_id: (hora_entrada, dias_teletrabajo)}."""
    _exigir_pronostico()
    empresa = obtener_empresa(db, empresa_id)
    p = ParametrosCosto.desde_config()
    viajes = _viajes(empresa)
    filas, resultados, aproximadas = [], [], 0
    for t in empresa.trabajadores:
        hora, tele = (horarios or {}).get(t.id, _base(t))
        v = viajes[t.id]
        r = evaluar(v, t.salario_mensual, hora, tele, p)
        resultados.append(r)
        aproximadas += v.ruta_ida.aproximada
        filas.append(E.DiagnosticoTrabajador(
            trabajador_id=t.id, codigo=t.codigo, zona=t.zona, area=t.area, hora_entrada=hora,
            dias_teletrabajo=tele, dias_en_casa=list(r.dias_en_casa), tramos_ida=_tramos(v.tramos_ida), tramos_vuelta=_tramos(v.tramos_vuelta),
            cobertura=v.cobertura, retraso_ida_min=r.retraso_ida_min, retraso_vuelta_min=r.retraso_vuelta_min,
            horas_mes=r.horas_mes, costo_mes_q=r.costo_mes_q, colchon_min=r.colchon_min,
            minutos_libres=r.minutos_libres, horas_viaje_mes=r.horas_viaje_mes, ruta_aproximada=v.ruta_ida.aproximada,
        ))
    advertencias = []
    if aproximadas:
        advertencias.append(f"{aproximadas} rutas en línea recta: falta OSRM (solo desarrollo).")
    sin = sum(f.cobertura == "sin_cobertura" for f in filas)
    sin_dato = sum(f.cobertura != "sin_cobertura" and f.costo_mes_q is None for f in filas)
    if sin_dato:
        advertencias.append(f"{sin_dato} trabajadores con cobertura pero sin dato a su hora: no suman al total.")
    if sin:
        advertencias.append(f"{sin} trabajadores no pasan por ningún corredor medido: costo 0 (desconocido).")
    # sin cobertura el colchón es 0 por falta de datos (D-04), no por tráfico: no entra al promedio
    colchones = [f.colchon_min for f in filas if f.colchon_min is not None and f.cobertura != "sin_cobertura"]
    horas_total = round(sum(f.horas_mes or 0 for f in filas), 1)
    resumen = E.ResumenDiagnostico(
        empresa_id=empresa.id, n_trabajadores=len(filas), n_con_cobertura=len(filas) - sin,
        n_parcial=sum(f.cobertura == "parcial" for f in filas), n_sin_dato=sin_dato,
        horas_mes_total=horas_total,
        costo_mes_total_q=round(sum(f.costo_mes_q or 0 for f in filas), 2),
        horas_mes_total_p25=round(sum(r.horas_mes_p25 or 0 for r in resultados), 1),
        horas_mes_total_p75=round(sum(r.horas_mes_p75 or 0 for r in resultados), 1),
        costo_mes_total_q_p25=round(sum(r.costo_mes_q_p25 or 0 for r in resultados), 2),
        costo_mes_total_q_p75=round(sum(r.costo_mes_q_p75 or 0 for r in resultados), 2),
        colchon_medio_min=round(sum(colchones) / len(colchones), 2) if colchones else None,
        horas_viaje_mes_total=round(sum(r.horas_viaje_mes or 0 for r in resultados), 1),
        horas_por_persona_cubierta=round(horas_total / (len(filas) - sin), 2) if len(filas) > sin else None,
        fuente_pronostico=pronostico.fuente(), advertencias=advertencias,
    )
    return E.Diagnostico(resumen=resumen, trabajadores=filas)


def optimizar_empresa(db: Session, empresa_id: int, datos: E.OptimizarIn) -> E.Comparacion:
    _exigir_pronostico()
    empresa = obtener_empresa(db, empresa_id)
    p = ParametrosCosto.desde_config()
    viajes = _viajes(empresa)
    trabajadores = [
        TrabajadorOpt(t.id, t.area, t.salario_mensual, t.hora_entrada, (t.ventana_inicio, t.ventana_fin),
                      _dias_tele_optimizar(t, datos.usar_teletrabajo and t.area not in (datos.areas_fijas or [])),
                      viajes[t.id])
        for t in empresa.trabajadores
    ]
    avisos: list[str] = []
    areas = {t.area for t in empresa.trabajadores}
    for a in sorted({*(datos.areas_fijas or []), *(r.area for r in datos.restricciones if r.area)} - areas):
        avisos.append(f"El área «{a}» no existe en esta planilla: se ignora (áreas: {', '.join(sorted(areas))}).")
    elegido = optimizar(trabajadores, [r.model_dump() for r in datos.restricciones], datos.paso_min, p,
                        datos.ahorro_minimo_min, cambio_max_min=datos.cambio_max_min,
                        max_por_franja=datos.max_por_franja, areas_fijas=datos.areas_fijas, avisos=avisos)
    tele = _tele_que_ahorra(empresa, trabajadores, elegido, viajes, p, datos.ahorro_minimo_min)
    asignacion = {tid: (o.hora, tele[tid]) for tid, o in elegido.items()}
    return _comparar(db, empresa_id, "Horario optimizado", asignacion, avisos)


def _tele_que_ahorra(empresa: Empresa, trabajadores: list[TrabajadorOpt], elegido: dict, viajes: dict[int, Viaje],
                     p: ParametrosCosto, ahorro_minimo_min: float) -> dict[int, int]:
    """Días de casa finales: los días extra solo se dan a quien con ellos ahorra al menos `ahorro_minimo_min`
    minutos de tráfico al mes (D-23, igual que mover la hora); al resto se le dejan sus días de hoy."""
    actuales = {t.id: t.dias_teletrabajo_actuales or 0 for t in empresa.trabajadores}
    salario = {t.id: t.salario_mensual for t in empresa.trabajadores}
    tele: dict[int, int] = {}
    for t in trabajadores:
        dias, hoy = t.dias_tele, actuales[t.id]
        if dias > hoy:
            hora = elegido[t.id].hora
            con = evaluar(viajes[t.id], salario[t.id], hora, dias, p).horas_mes
            sin = evaluar(viajes[t.id], salario[t.id], hora, hoy, p).horas_mes
            if con is None or sin is None or (sin - con) * 60 < ahorro_minimo_min:
                dias = hoy
        tele[t.id] = dias
    return tele


def _dias_tele_optimizar(t: Trabajador, usar_teletrabajo: bool) -> int:
    """Con teletrabajo, cada quien que puede llega a su máximo; sin él, se conservan los días actuales."""
    actuales = t.dias_teletrabajo_actuales or 0
    if usar_teletrabajo and t.puede_teletrabajar:
        return max(actuales, t.dias_teletrabajo_max)
    return actuales


def _aplicar_cambios(empresa: Empresa, cambios: list[E.CambioEscenario]) -> dict[int, tuple[str, int]]:
    asignacion: dict[int, tuple[str, int]] = {}
    for t in empresa.trabajadores:
        hora, tele = _base(t)
        for c in cambios:
            if c.zona not in (None, t.zona) or c.area not in (None, t.area):
                continue
            if c.solo_si_puede_teletrabajar and not t.puede_teletrabajar:
                continue
            hora = c.hora_entrada or hora
            if c.dias_teletrabajo is not None:
                # "a quien pueda" amplía el teletrabajo: nunca baja los días que ya tiene
                tele = max(tele, c.dias_teletrabajo) if c.solo_si_puede_teletrabajar else c.dias_teletrabajo
        asignacion[t.id] = (hora, tele)
    return asignacion


def escenario(db: Session, empresa_id: int, datos: E.EscenarioIn) -> E.Comparacion:
    empresa = obtener_empresa(db, empresa_id)
    avisos = []
    if not datos.cambios:
        avisos.append("El escenario no tiene cambios: es igual a la situación actual.")
    for i, c in enumerate(datos.cambios, 1):
        # REST no valida nombres (MCP sí, en herramientas.py): una zona o área mal escrita no debe pasar callada
        if not any(c.zona in (None, t.zona) and c.area in (None, t.area) for t in empresa.trabajadores):
            quien = " y ".join(x for x in (f"zona «{c.zona}»" if c.zona else "", f"área «{c.area}»" if c.area else "") if x)
            avisos.append(f"El cambio {i} no aplica a nadie: ningún trabajador con {quien or 'esos filtros'}.")
    return _comparar(db, empresa_id, datos.nombre, _aplicar_cambios(empresa, datos.cambios), avisos)


def escenarios_predefinidos() -> list[E.EscenarioPredefinido]:
    return [E.EscenarioPredefinido(**e) for e in cargar_yaml("escenarios_demo.yaml")["escenarios"]]


def escenario_predefinido(db: Session, empresa_id: int, nombre: str) -> E.Comparacion:
    esc = next((e for e in escenarios_predefinidos() if e.nombre == nombre.strip().lower()), None)
    if esc is None:
        raise HTTPException(404, f"No existe el escenario predefinido '{nombre}' (ver GET /escenarios-predefinidos)")
    _exigir_pronostico()
    empresa = obtener_empresa(db, empresa_id)
    asignacion = _aplicar_cambios(empresa, esc.cambios)
    if esc.turnos:
        p = ParametrosCosto.desde_config()
        viajes = _viajes(empresa)
        for t in empresa.trabajadores:
            tele = asignacion[t.id][1]
            opciones = [(evaluar(viajes[t.id], t.salario_mensual, h, tele, p), h) for h in esc.turnos]
            # el turno con menos horas; sin dato, el primero (no hay con qué elegir)
            _, mejor = min(opciones, key=lambda x: (x[0].horas_mes is None, x[0].horas_mes or 0.0))
            asignacion[t.id] = (mejor, tele)
    avisos = []
    for r in esc.restricciones:
        grupo = [t for t in empresa.trabajadores if r.area in (None, t.area)]
        dentro = sum(a_min(asignacion[t.id][0]) <= a_min(r.hora) for t in grupo)
        if grupo and dentro < r.minimo * len(grupo):
            avisos.append(f"No se cumple: {r.minimo:.0%} de {r.area or 'la empresa'} adentro a las {r.hora} "
                          f"(hay {dentro} de {len(grupo)}).")
    return _comparar(db, empresa_id, esc.titulo, asignacion, avisos)


UMBRAL_CONCENTRACION = 0.40   # el cuartil de salario más alto (25 % de la gente) se lleva más del 40 % del ahorro


def _grupos_equidad(ahorros: dict[int, float], grupo_de: dict[int, str], orden: list[str]) -> list[E.GrupoEquidad]:
    total = sum(ahorros.values())
    salida = []
    for g in orden:
        ids = [tid for tid, x in grupo_de.items() if x == g]
        if not ids:
            continue
        a = sum(ahorros.get(tid, 0.0) for tid in ids)
        salida.append(E.GrupoEquidad(grupo=g, n=len(ids), ahorro_horas_mes=round(a, 1),
                                     ahorro_horas_por_persona=round(a / len(ids), 2),
                                     fraccion_del_ahorro=round(a / total, 3) if total > 0 else None))
    return salida


def _ahorros(base: E.Diagnostico, nuevo: E.Diagnostico) -> dict[int, float]:
    """Horas de tráfico al mes que se ahorra cada trabajador (base − escenario; sin dato cuenta 0)."""
    horas_base = {f.trabajador_id: f.horas_mes or 0.0 for f in base.trabajadores}
    return {f.trabajador_id: horas_base.get(f.trabajador_id, 0.0) - (f.horas_mes or 0.0) for f in nuevo.trabajadores}


def _equidad(empresa: Empresa, ahorros: dict[int, float]) -> E.Equidad:
    """Ahorro de horas por cuartil de salario y por zona: ¿el ahorro se va a quien más gana?"""
    ordenados = sorted(empresa.trabajadores, key=lambda t: (t.salario_mensual, t.id))
    n = len(ordenados)
    cuartil = {t.id: min(4, i * 4 // n + 1) for i, t in enumerate(ordenados)} if n else {}
    etiquetas = {}
    for q in range(1, 5):
        sal = [t.salario_mensual for t in ordenados if cuartil[t.id] == q]
        if sal:
            etiquetas[q] = f"Cuartil {q} (Q{min(sal):,.0f}–Q{max(sal):,.0f})"
    por_cuartil = _grupos_equidad(ahorros, {tid: etiquetas[q] for tid, q in cuartil.items()},
                                  [etiquetas[q] for q in sorted(etiquetas)])
    zonas = {t.id: t.zona for t in empresa.trabajadores}
    por_zona = _grupos_equidad(ahorros, zonas, sorted(set(zonas.values())))
    alto = por_cuartil[-1].fraccion_del_ahorro if len(por_cuartil) == 4 else None
    return E.Equidad(por_cuartil_salario=por_cuartil, por_zona=por_zona,
                     concentrado_en_cuartil_alto=alto is not None and alto > UMBRAL_CONCENTRACION)


def _rango_ahorro(central: float, con_p25: float, con_p75: float, decimales: int) -> tuple[float, float]:
    """Cota baja y alta del ahorro: el ahorro con el tráfico p25 (día bueno), con el p75 (día malo) y
    el central. Recalcular con p25/p75 no es un percentil del ahorro: puede salir invertido o dejar
    la estimación central fuera; el rango que se muestra siempre la contiene y va ordenado."""
    valores = (central, con_p25, con_p75)
    return round(min(valores), decimales), round(max(valores), decimales)


def _comparar(db: Session, empresa_id: int, nombre: str, asignacion: dict[int, tuple[str, int]],
              avisos: list[str] | None = None) -> E.Comparacion:
    empresa = obtener_empresa(db, empresa_id)
    actual = {t.id: _base(t) for t in empresa.trabajadores}
    d_base = diagnostico(db, empresa_id)
    d_nuevo = diagnostico(db, empresa_id, asignacion)
    base, nuevo = d_base.resumen, d_nuevo.resumen
    # horario nuevo con los días de casa de hoy: separa lo que da escalonar de lo que da el teletrabajo
    solo_hora = {tid: (hora, actual[tid][1]) for tid, (hora, _) in asignacion.items() if tid in actual}
    escalonado = diagnostico(db, empresa_id, solo_hora).resumen
    ahorros = _ahorros(d_base, d_nuevo)
    equidad = _equidad(empresa, ahorros)
    advertencias = list(avisos or [])
    empeoran = sum(1 for a in ahorros.values() if a < -0.05)
    if empeoran:
        advertencias.append(f"{empeoran} {'persona pierde' if empeoran == 1 else 'personas pierden'} horas con este "
                            "horario: un escenario aplica la misma regla a todos, a diferencia del optimizador.")
    if equidad.concentrado_en_cuartil_alto:
        advertencias.append("El ahorro se concentra en el cuartil de salario más alto "
                            f"(más del {UMBRAL_CONCENTRACION:.0%} de las horas devueltas).")
    ahorro_h = base.horas_mes_total - nuevo.horas_mes_total
    ahorro_q = base.costo_mes_total_q - nuevo.costo_mes_total_q
    rango_h = _rango_ahorro(ahorro_h, base.horas_mes_total_p25 - nuevo.horas_mes_total_p25,
                            base.horas_mes_total_p75 - nuevo.horas_mes_total_p75, 1)
    rango_q = _rango_ahorro(ahorro_q, base.costo_mes_total_q_p25 - nuevo.costo_mes_total_q_p25,
                            base.costo_mes_total_q_p75 - nuevo.costo_mes_total_q_p75, 2)
    return E.Comparacion(
        nombre=nombre,
        base_costo_mes_q=base.costo_mes_total_q, escenario_costo_mes_q=nuevo.costo_mes_total_q,
        ahorro_mes_q=round(base.costo_mes_total_q - nuevo.costo_mes_total_q, 2),
        base_horas_mes=base.horas_mes_total, escenario_horas_mes=nuevo.horas_mes_total,
        ahorro_horas_mes=round(base.horas_mes_total - nuevo.horas_mes_total, 1),
        ahorro_horas_mes_p25=rango_h[0], ahorro_horas_mes_p75=rango_h[1],
        ahorro_mes_q_p25=rango_q[0], ahorro_mes_q_p75=rango_q[1],
        colchon_base_min=base.colchon_medio_min, colchon_escenario_min=nuevo.colchon_medio_min,
        ahorro_por_escalonar_horas=round(base.horas_mes_total - escalonado.horas_mes_total, 1),
        ahorro_por_teletrabajo_horas=round(escalonado.horas_mes_total - nuevo.horas_mes_total, 1),
        horas_viaje_evitadas_mes=round(base.horas_viaje_mes_total - nuevo.horas_viaje_mes_total, 1),
        n_cambios=sum(1 for tid, a in asignacion.items() if tid in actual and a != actual[tid]),
        # F6: ahorro por persona para la tabla "quién cambia" (asignacion es un dict libre: el contrato no cambia)
        asignacion={tid: {"hora_entrada": h, "dias_teletrabajo": d, "ahorro_horas_mes": round(ahorros.get(tid, 0.0), 2)}
                    for tid, (h, d) in asignacion.items()},
        equidad=equidad, advertencias=advertencias,
    )


def trabajador_desde_entrada(empresa_id: int, d: E.TrabajadorIn, ubicacion_aproximada: bool = False) -> Trabajador:
    datos = d.model_dump()
    datos["ventana_inicio"] = datos["ventana_inicio"] or d.hora_entrada
    datos["ventana_fin"] = datos["ventana_fin"] or d.hora_entrada
    datos["lat"], datos["lon"] = round(d.lat, 3), round(d.lon, 3)     # F8: ~100 m, no la casa exacta
    return Trabajador(empresa_id=empresa_id, ubicacion_aproximada=ubicacion_aproximada, **datos)


# Tope de planilla: el diagnóstico y el optimizador recorren a cada persona con el pronóstico y OSRM
# (medido el 10-dic con el compose: 1,000 personas ≈ 27 s de diagnóstico y ≈ 80 s de optimizador; 20,000
# dejaron la API saturada varios minutos). Es una herramienta para empresas pequeñas y medianas (D-05).
MAX_TRABAJADORES = 1000

_MENSAJES = {
    "greater_than": "Debe ser mayor que {gt}",
    "greater_than_equal": "Debe ser mayor o igual que {ge}",
    "less_than": "Debe ser menor que {lt}",
    "less_than_equal": "Debe ser menor o igual que {le}",
    "string_pattern_mismatch": "Formato HH:MM de 24 horas (p. ej. 08:30)",
    "float_parsing": "Debe ser un número, sin separador de miles (p. ej. 5000.50)",
    "int_parsing": "Debe ser un número entero",
    "bool_parsing": "Escribe «sí» o «no»",
    "missing": "Falta el valor",
}


def mensaje_validacion(error: dict) -> str:
    """Error de pydantic en español para RRHH (el texto en inglés de pydantic no llega al usuario)."""
    plantilla = _MENSAJES.get(error.get("type", ""))
    if plantilla is None:
        return error.get("msg", "Valor inválido")
    try:
        ctx = {k: f"{v:g}" if isinstance(v, float) else v for k, v in (error.get("ctx") or {}).items()}
        return plantilla.format(**ctx)
    except (KeyError, IndexError):
        return error.get("msg", "Valor inválido")


def incoherencias(d: E.TrabajadorIn) -> list[tuple[str, str]]:
    """Datos que pasan el esquema pero no tienen sentido juntos: (campo, mensaje)."""
    errores: list[tuple[str, str]] = []
    ini, fin = d.ventana_inicio or d.hora_entrada, d.ventana_fin or d.hora_entrada
    if a_min(ini) > a_min(fin):
        errores.append(("ventana_fin", "La ventana termina antes de empezar"))
    elif not a_min(ini) <= a_min(d.hora_entrada) <= a_min(fin):
        errores.append(("hora_entrada", f"La hora de entrada debe estar dentro de su ventana ({ini}–{fin})"))
    if not d.puede_teletrabajar and (d.dias_teletrabajo_max or d.dias_teletrabajo_actuales):
        errores.append(("puede_teletrabajar", "Tiene días de teletrabajo pero dice que no puede teletrabajar"))
    elif d.dias_teletrabajo_actuales > d.dias_teletrabajo_max:
        errores.append(("dias_teletrabajo_actuales", "Teletrabaja hoy más días que su máximo permitido"))
    return errores


def exigir_tope(n_total: int) -> None:
    if n_total > MAX_TRABAJADORES:
        raise HTTPException(422, f"La planilla tendría {n_total:,} personas; el máximo es {MAX_TRABAJADORES:,}.")


def _hora_con_cero(valor: str) -> str:
    """Excel guarda 8:00 sin el cero: se acepta como 08:00."""
    return f"0{valor}" if len(valor) == 4 and valor[1] == ":" and valor[0].isdigit() else valor


# --- Planilla por CSV pensada para RRHH (F8, tarea 3) ---

COLUMNAS_PLANILLA = ["codigo", "zona", "lat", "lon", "salario_mensual", "hora_entrada", "ventana_inicio",
                     "ventana_fin", "puede_teletrabajar", "dias_teletrabajo_max", "dias_teletrabajo_actuales", "area"]
OBLIGATORIAS = ["codigo", "zona", "salario_mensual", "hora_entrada"]
EJEMPLO_PLANILLA = [
    ["A-001", "Mixco", "14.633", "-90.606", "5500", "08:00", "07:00", "09:00", "sí", "2", "1", "Operaciones"],
    ["A-002", "Villa Nueva", "", "", "4800", "07:30", "", "", "no", "0", "0", "Ventas"],
    ["A-003", "zona 15", "", "", "9500", "08:30", "08:00", "09:00", "sí", "1", "0", "Administración"],
]
_SI_NO = {"si": "true", "sí": "true", "no": "false"}


def plantilla_csv() -> str:
    salida = io.StringIO()
    w = csv.writer(salida, lineterminator="\n")
    w.writerow(COLUMNAS_PLANILLA)
    w.writerows(EJEMPLO_PLANILLA)
    return salida.getvalue()


def _clave_zona(texto: str) -> str:
    """'Zona 15', 'zona 15' y 'ZONA  15' son la misma; 'Petapa' sin tilde también (sin distinguir tildes)."""
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return " ".join(sin_tildes.casefold().split())


def _zonas() -> dict[str, dict]:
    return {_clave_zona(z["nombre"]): z for z in cargar_yaml("zonas.yaml")["zonas"]}


def importar_planilla(texto: str, empresa_id: int, semilla: int = 42) -> tuple[list[Trabajador], list[E.ErrorFila]]:
    """Valida todo el CSV. Devuelve los trabajadores solo si no hay ningún error (todo o nada).

    Sin lat/lon: punto dentro del radio de la zona (config/zonas.yaml), reproducible con `semilla` y el código,
    y ubicacion_aproximada=True. Solo se guarda el código del trabajador (nunca nombres)."""
    lector = csv.DictReader(io.StringIO(texto))
    columnas = [c.strip().lower() for c in (lector.fieldnames or [])]
    faltan = [c for c in OBLIGATORIAS if c not in columnas]
    if faltan:
        return [], [E.ErrorFila(fila=1, campo=c, mensaje="Falta la columna (descarga la plantilla)") for c in faltan]
    lector.fieldnames = columnas
    zonas = _zonas()
    nuevos: list[Trabajador] = []
    errores: list[E.ErrorFila] = []
    vistos: set[str] = set()
    for i, crudo in enumerate(lector, start=2):
        f = {k: (v or "").strip() for k, v in crudo.items() if k in COLUMNAS_PLANILLA}
        if not any(f.values()):
            continue                                       # fila vacía
        errores_fila: list[E.ErrorFila] = []
        if f["codigo"] in vistos:
            errores_fila.append(E.ErrorFila(fila=i, campo="codigo", mensaje="Código repetido en el archivo"))
        vistos.add(f["codigo"])
        zona = zonas.get(_clave_zona(f.get("zona", "")))
        if zona is None:
            errores_fila.append(E.ErrorFila(fila=i, campo="zona", mensaje=(
                f"Zona desconocida «{f.get('zona', '')}». Válidas: " + ", ".join(z["nombre"] for z in zonas.values()))))
        else:
            f["zona"] = zona["nombre"]
        aproximada = not f.get("lat") and not f.get("lon")
        if aproximada and zona is not None:
            rng = random.Random(f"{semilla}:{f['codigo']}")
            f["lat"], f["lon"] = punto_en_zona(zona, rng.random(), rng.random())
        elif not aproximada and not (f.get("lat") and f.get("lon")):
            campo = "lon" if f.get("lat") else "lat"
            errores_fila.append(E.ErrorFila(fila=i, campo=campo, mensaje="Pon latitud y longitud, o deja las dos vacías"))
        if "puede_teletrabajar" in f:                    # RRHH escribe "sí"/"no"; vacío = no
            f["puede_teletrabajar"] = _SI_NO.get(f["puede_teletrabajar"].lower(), f["puede_teletrabajar"]) or "false"
        if f.get("dias_teletrabajo_max") == "":
            f["dias_teletrabajo_max"] = "0"
        if f.get("area") == "":
            del f["area"]                                  # usa el valor por defecto ("General")
        for campo in ("hora_entrada", "ventana_inicio", "ventana_fin"):
            if f.get(campo):
                f[campo] = _hora_con_cero(f[campo])
        try:
            entrada = E.TrabajadorIn(**f)
        except ValidationError as err:
            ya = {x.campo for x in errores_fila} | ({"lat", "lon"} if aproximada else set())
            errores_fila += [E.ErrorFila(fila=i, campo=str(e["loc"][0]) if e["loc"] else "",
                                         mensaje=mensaje_validacion(e))
                             for e in err.errors() if (str(e["loc"][0]) if e["loc"] else "") not in ya]
            entrada = None
        if entrada is not None:
            errores_fila += [E.ErrorFila(fila=i, campo=c, mensaje=m) for c, m in incoherencias(entrada)]
        if errores_fila or entrada is None:
            errores.extend(errores_fila)
            continue
        nuevos.append(trabajador_desde_entrada(empresa_id, entrada, ubicacion_aproximada=aproximada))
    if not nuevos and not errores:
        errores.append(E.ErrorFila(fila=1, campo="", mensaje="El archivo no tiene trabajadores"))
    if len(nuevos) > MAX_TRABAJADORES:
        errores.append(E.ErrorFila(fila=1, campo="", mensaje=(
            f"El archivo tiene {len(nuevos):,} personas; el máximo es {MAX_TRABAJADORES:,}.")))
    return ([] if errores else nuevos), errores
