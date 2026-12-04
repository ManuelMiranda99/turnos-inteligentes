"""Optimizador de horarios (versión del esqueleto: búsqueda exhaustiva por trabajador + reparación).

1. Para cada trabajador prueba cada hora de entrada de su ventana (cada `paso_min`) y elige la que le deja
   menos horas perdidas al mes (D-20; el colchón de salida desempata), pero solo lo mueve si ahorra al menos
   `ahorro_minimo_min` minutos al mes (D-16): quien no ahorra se queda igual. Los quetzales solo se reportan.
2. Repara restricciones de cobertura ("al menos el 80 % de Ventas debe haber entrado a las 09:00")
   moviendo a quienes aumenten menos el costo.
F3 lo reemplaza por un modelo de programación entera (PuLP) si las restricciones crecen.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.dominio.diagnostico import Resultado, Viaje, evaluar
from app.dominio.costo import ParametrosCosto
from app.dominio.tiempo import a_min, candidatos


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


DESEMPATE_COLCHON = 0.01   # horas por minuto de colchón: solo decide entre opciones casi iguales


def _horas(o: Opcion) -> float:
    return o.resultado.horas_mes if o.resultado.horas_mes is not None else float("inf")


def _costo(o: Opcion) -> float:
    """Objetivo del optimizador (D-20): horas perdidas al mes + 0.01 × colchón de salida (desempate)."""
    return _horas(o) + DESEMPATE_COLCHON * (o.resultado.colchon_min or 0.0)


def optimizar(trabajadores: list[TrabajadorOpt], restricciones: list[dict], paso_min: int,
              p: ParametrosCosto, ahorro_minimo_min: float = 30.0) -> dict[int, Opcion]:
    opciones: dict[int, list[Opcion]] = {}
    elegido: dict[int, Opcion] = {}
    for t in trabajadores:
        horas = candidatos(*t.ventana, paso_min)
        if t.hora_actual not in horas:
            horas.append(t.hora_actual)
        ops = [Opcion(h, evaluar(t.viaje, t.salario, h, t.dias_tele, p)) for h in horas]
        opciones[t.id] = ops
        actual = next(o for o in ops if o.hora == t.hora_actual)
        mejor = min(ops, key=_costo)
        ahorro_min = (_horas(actual) - _horas(mejor)) * 60
        elegido[t.id] = mejor if ahorro_min >= ahorro_minimo_min and ahorro_min > 0 else actual

    for r in restricciones:
        grupo = [t for t in trabajadores if r.get("area") in (None, t.area)]
        if not grupo:
            continue
        limite = a_min(r["hora"])
        necesarios = int(-(-r["minimo"] * len(grupo) // 1))   # techo
        dentro = [t for t in grupo if a_min(elegido[t.id].hora) <= limite]
        faltan = necesarios - len(dentro)
        if faltan <= 0:
            continue
        movibles = []
        for t in grupo:
            if a_min(elegido[t.id].hora) <= limite:
                continue
            validas = [o for o in opciones[t.id] if a_min(o.hora) <= limite]
            if validas:
                mejor = min(validas, key=_costo)
                movibles.append((_costo(mejor) - _costo(elegido[t.id]), t.id, mejor))
        for _, tid, mejor in sorted(movibles, key=lambda x: x[0])[:faltan]:
            elegido[tid] = mejor
    return elegido
