"""Optimizador de horarios: búsqueda exhaustiva por trabajador + reparación voraz de restricciones.

1. Para cada trabajador prueba cada hora de entrada de su ventana (cada `paso_min`) y elige la que le deja
   menos horas perdidas al mes (D-20; el colchón de salida desempata), pero solo lo mueve si ahorra al menos
   `ahorro_minimo_min` minutos al mes (D-23): quien no ahorra se queda igual. Los quetzales solo se reportan.
2. Restricciones (F3):
   - **Nadie empeora:** una hora con más horas de tráfico que la actual nunca se elige, ni al reparar.
   - **Cambio máximo** (`cambio_max_min`): nadie se mueve más de esos minutos de su hora actual.
   - **Áreas fijas** (`areas_fijas`): esas áreas conservan su hora.
   - **Cobertura** ("al menos el 80 % de Ventas debe haber entrado a las 09:00"): se repara moviendo a
     quienes aumenten menos las horas.
   - **Capacidad de entrada** (`max_por_franja`): máximo de personas entrando a la misma hora; se repara
     sacando de la franja llena a quienes pierdan menos, sin romper la cobertura.
   Lo que no se puede cumplir sin empeorar a nadie se informa en `avisos`, no se fuerza.
F3: PuLP solo si la reparación voraz deja de alcanzar (ver docs/fases/F3-metricas-optimizador.md).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from app.dominio.costo import ParametrosCosto
from app.dominio.diagnostico import Resultado, Viaje, evaluar
from app.dominio.tiempo import a_min, candidatos

DESEMPATE_COLCHON = 0.01   # horas por minuto de colchón: solo decide entre opciones casi iguales
TOLERANCIA_H = 1e-9


@dataclass
class Opcion:
    hora: str
    resultado: Resultado


@dataclass
class TrabajadorOpt:
    id: int
    area: str
    salario: float
    hora_actual: str
    ventana: tuple[str, str]
    dias_tele: int
    viaje: Viaje


def _horas(o: Opcion) -> float:
    return o.resultado.horas_mes if o.resultado.horas_mes is not None else float("inf")


def _costo(o: Opcion) -> float:
    """Objetivo del optimizador (D-20): horas perdidas al mes + 0.01 × colchón de salida (desempate)."""
    return _horas(o) + DESEMPATE_COLCHON * (o.resultado.colchon_min or 0.0)


def _horas_candidatas(t: TrabajadorOpt, paso_min: int, cambio_max_min: int | None,
                      areas_fijas: set[str]) -> list[str]:
    if t.area in areas_fijas:
        return [t.hora_actual]
    horas = candidatos(*t.ventana, paso_min)
    if cambio_max_min is not None:
        horas = [h for h in horas if abs(a_min(h) - a_min(t.hora_actual)) <= cambio_max_min]
    if t.hora_actual not in horas:
        horas.append(t.hora_actual)
    return horas


def _necesarios(r: dict, grupo: list[TrabajadorOpt]) -> int:
    return int(-(-r["minimo"] * len(grupo) // 1))   # techo


def optimizar(trabajadores: list[TrabajadorOpt], restricciones: list[dict], paso_min: int,
              p: ParametrosCosto, ahorro_minimo_min: float = 30.0, *, cambio_max_min: int | None = None,
              max_por_franja: int | None = None, areas_fijas: list[str] | None = None,
              avisos: list[str] | None = None) -> dict[int, Opcion]:
    """Devuelve la opción elegida por trabajador. `avisos` (si se pasa) recibe las restricciones que no se
    pudieron cumplir sin empeorar a nadie."""
    avisos = avisos if avisos is not None else []
    fijas = set(areas_fijas or [])
    opciones: dict[int, list[Opcion]] = {}
    actual: dict[int, Opcion] = {}
    elegido: dict[int, Opcion] = {}
    for t in trabajadores:
        horas = _horas_candidatas(t, paso_min, cambio_max_min, fijas)
        ops = [Opcion(h, evaluar(t.viaje, t.salario, h, t.dias_tele, p)) for h in horas]
        actual[t.id] = next(o for o in ops if o.hora == t.hora_actual)
        # nadie empeora: solo opciones con horas ≤ las de su hora actual (sin dato = no se toca)
        tope = _horas(actual[t.id])
        opciones[t.id] = [o for o in ops if o is actual[t.id] or _horas(o) <= tope + TOLERANCIA_H]
        mejor = min(opciones[t.id], key=_costo)
        ahorro_min = (tope - _horas(mejor)) * 60
        elegido[t.id] = mejor if ahorro_min >= ahorro_minimo_min and ahorro_min > 0 else actual[t.id]

    ocupacion = Counter(o.hora for o in elegido.values())

    def asignar(tid: int, o: Opcion) -> None:
        ocupacion[elegido[tid].hora] -= 1
        ocupacion[o.hora] += 1
        elegido[tid] = o

    def cabe(hora: str, sale_de: str | None = None) -> bool:
        if max_por_franja is None or hora == sale_de:
            return True
        return ocupacion[hora] < max_por_franja

    grupos = [(r, [t for t in trabajadores if r.get("area") in (None, t.area)]) for r in restricciones]
    ids_grupo = [{t.id for t in g} for _, g in grupos]

    def cobertura_ok(tid: int, hora_nueva: str) -> bool:
        """¿Mover a `tid` a `hora_nueva` mantiene todas las coberturas que hoy se cumplen?"""
        for (r, grupo), ids in zip(grupos, ids_grupo):
            if tid not in ids:
                continue
            limite = a_min(r["hora"])
            if a_min(elegido[tid].hora) <= limite < a_min(hora_nueva):
                dentro = sum(a_min(elegido[g.id].hora) <= limite for g in grupo)
                if dentro - 1 < _necesarios(r, grupo):
                    return False
        return True

    # cobertura: mover a quien menos horas agregue a una hora ≤ límite (y con lugar en esa franja)
    for r, grupo in grupos:
        if not grupo:
            continue
        limite = a_min(r["hora"])
        faltan = _necesarios(r, grupo) - sum(a_min(elegido[t.id].hora) <= limite for t in grupo)
        if faltan <= 0:
            continue
        movibles = []
        for t in grupo:
            if a_min(elegido[t.id].hora) > limite:
                validas = [o for o in opciones[t.id] if a_min(o.hora) <= limite]
                if validas:
                    mejor = min(validas, key=_costo)
                    movibles.append((_costo(mejor) - _costo(elegido[t.id]), t.id, mejor))
        for _, tid, mejor in sorted(movibles, key=lambda x: x[0]):
            if faltan <= 0:
                break
            if cabe(mejor.hora, elegido[tid].hora):
                asignar(tid, mejor)
                faltan -= 1
        if faltan > 0:
            avisos.append(f"Cobertura de {r.get('area') or 'toda la empresa'} a las {r['hora']}: faltan {faltan} "
                          "personas; no se pueden mover sin empeorar su viaje o salir de su ventana.")

    # capacidad: sacar de cada franja llena a quien menos pierda, hacia una franja con lugar
    if max_por_franja is not None:
        for hora, n in sorted(ocupacion.items()):
            exceso = n - max_por_franja
            if exceso <= 0:
                continue
            movidas = []
            for tid in [tid for tid, o in elegido.items() if o.hora == hora]:
                for o in opciones[tid]:
                    if o.hora != hora:
                        movidas.append((_costo(o) - _costo(elegido[tid]), tid, o))
            hechos: set[int] = set()
            for _, tid, o in sorted(movidas, key=lambda x: x[0]):
                if exceso <= 0:
                    break
                if tid in hechos or not cabe(o.hora) or not cobertura_ok(tid, o.hora):
                    continue
                asignar(tid, o)
                hechos.add(tid)
                exceso -= 1
            if exceso > 0:
                avisos.append(f"Capacidad: entran {max_por_franja + exceso} personas a las {hora} (máximo "
                              f"{max_por_franja}); no quedan franjas con lugar dentro de la ventana de esas personas sin "
                              "empeorar su viaje o la cobertura (probar un paso_min menor o un máximo mayor).")
    return elegido
