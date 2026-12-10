"""Une la base de datos con el dominio: diagnóstico, optimización y escenarios de una empresa."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import esquemas as E
from app.config import cargar_yaml
from app.dominio import pronostico
from app.dominio.costo import ParametrosCosto
from app.dominio.diagnostico import Viaje, evaluar, preparar_viaje
from app.dominio.generador import generar_trabajadores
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
                      _dias_tele_optimizar(t, datos.usar_teletrabajo), viajes[t.id])
        for t in empresa.trabajadores
    ]
    avisos: list[str] = []
    elegido = optimizar(trabajadores, [r.model_dump() for r in datos.restricciones], datos.paso_min, p,
                        datos.ahorro_minimo_min, cambio_max_min=datos.cambio_max_min,
                        max_por_franja=datos.max_por_franja, areas_fijas=datos.areas_fijas, avisos=avisos)
    tele = {t.id: t.dias_tele for t in trabajadores}
    asignacion = {tid: (o.hora, tele[tid]) for tid, o in elegido.items()}
    return _comparar(db, empresa_id, "Horario optimizado", asignacion, avisos)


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
    return _comparar(db, empresa_id, datos.nombre, _aplicar_cambios(empresa, datos.cambios))


def escenarios_predefinidos() -> list[E.EscenarioPredefinido]:
    return [E.EscenarioPredefinido(**e) for e in cargar_yaml("escenarios_demo.yaml")["escenarios"]]


def escenario_predefinido(db: Session, empresa_id: int, nombre: str) -> E.Comparacion:
    esc = next((e for e in escenarios_predefinidos() if e.nombre == nombre), None)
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


def _equidad(empresa: Empresa, base: E.Diagnostico, nuevo: E.Diagnostico) -> E.Equidad:
    """Ahorro de horas por cuartil de salario y por zona: ¿el ahorro se va a quien más gana?"""
    horas_base = {f.trabajador_id: f.horas_mes or 0.0 for f in base.trabajadores}
    ahorros = {f.trabajador_id: horas_base.get(f.trabajador_id, 0.0) - (f.horas_mes or 0.0) for f in nuevo.trabajadores}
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
    equidad = _equidad(empresa, d_base, d_nuevo)
    advertencias = list(avisos or [])
    if equidad.concentrado_en_cuartil_alto:
        advertencias.append("El ahorro se concentra en el cuartil de salario más alto "
                            f"(más del {UMBRAL_CONCENTRACION:.0%} de las horas devueltas).")
    return E.Comparacion(
        nombre=nombre,
        base_costo_mes_q=base.costo_mes_total_q, escenario_costo_mes_q=nuevo.costo_mes_total_q,
        ahorro_mes_q=round(base.costo_mes_total_q - nuevo.costo_mes_total_q, 2),
        base_horas_mes=base.horas_mes_total, escenario_horas_mes=nuevo.horas_mes_total,
        ahorro_horas_mes=round(base.horas_mes_total - nuevo.horas_mes_total, 1),
        ahorro_horas_mes_p25=round(base.horas_mes_total_p25 - nuevo.horas_mes_total_p25, 1),
        ahorro_horas_mes_p75=round(base.horas_mes_total_p75 - nuevo.horas_mes_total_p75, 1),
        ahorro_mes_q_p25=round(base.costo_mes_total_q_p25 - nuevo.costo_mes_total_q_p25, 2),
        ahorro_mes_q_p75=round(base.costo_mes_total_q_p75 - nuevo.costo_mes_total_q_p75, 2),
        colchon_base_min=base.colchon_medio_min, colchon_escenario_min=nuevo.colchon_medio_min,
        ahorro_por_escalonar_horas=round(base.horas_mes_total - escalonado.horas_mes_total, 1),
        ahorro_por_teletrabajo_horas=round(escalonado.horas_mes_total - nuevo.horas_mes_total, 1),
        horas_viaje_evitadas_mes=round(base.horas_viaje_mes_total - nuevo.horas_viaje_mes_total, 1),
        n_cambios=sum(1 for tid, a in asignacion.items() if tid in actual and a != actual[tid]),
        asignacion={tid: {"hora_entrada": h, "dias_teletrabajo": d} for tid, (h, d) in asignacion.items()},
        equidad=equidad, advertencias=advertencias,
    )


def trabajador_desde_entrada(empresa_id: int, d: E.TrabajadorIn) -> Trabajador:
    datos = d.model_dump()
    datos["ventana_inicio"] = datos["ventana_inicio"] or d.hora_entrada
    datos["ventana_fin"] = datos["ventana_fin"] or d.hora_entrada
    return Trabajador(empresa_id=empresa_id, **datos)
