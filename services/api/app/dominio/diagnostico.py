"""Cálculo de horas perdidas y costo por trabajador, y evaluación de una asignación de horarios.

Supuestos del esqueleto (ver docs/limitaciones.md):
- La empresa es pequeña frente al flujo de la ciudad: cambiar sus horarios NO cambia el tráfico.
- Se usa el retraso de la franja de salida de casa (ida) y de salida de la sede (vuelta) para TODO el
  trayecto, ponderado por la fracción de cada corredor recorrida. El retraso fuera de los corredores
  medidos no se conoce y se toma como 0 (subestima).
- Lunes a viernes; los días de teletrabajo no tienen costo de viaje.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import mean

from app.dominio import pronostico
from app.dominio.cobertura import Tramo, tramos_en_ruta
from app.dominio.costo import ParametrosCosto, costo_viaje_q
from app.dominio.rutas import Ruta, obtener_ruta
from app.dominio.tiempo import a_min

DIAS = range(5)


@dataclass(frozen=True)
class Viaje:
    """Lo que no cambia al mover el horario: rutas y corredores de ida y vuelta."""

    ruta_ida: Ruta
    ruta_vuelta: Ruta
    tramos_ida: tuple[Tramo, ...]
    tramos_vuelta: tuple[Tramo, ...]

    @property
    def cobertura(self) -> str:
        if self.tramos_ida or self.tramos_vuelta:
            return "cubierto" if self.tramos_ida and self.tramos_vuelta else "parcial"
        return "sin_cobertura"


@dataclass(frozen=True)
class Resultado:
    retraso_ida_min: float | None
    retraso_vuelta_min: float | None
    horas_mes: float | None
    costo_mes_q: float | None


def preparar_viaje(casa: tuple[float, float], sede: tuple[float, float]) -> Viaje:
    ida, vuelta = obtener_ruta(casa, sede), obtener_ruta(sede, casa)
    return Viaje(ida, vuelta, tuple(tramos_en_ruta(ida.puntos)), tuple(tramos_en_ruta(vuelta.puntos)))


def _retraso_s(tramos: tuple[Tramo, ...], dow: int, minuto: float) -> float | None:
    if not tramos:
        return 0.0
    total, alguno = 0.0, False
    for t in tramos:
        r = pronostico.retraso(t.route_id, dow, minuto)
        if r is not None:
            total += t.fraccion * max(0.0, r[0])
            alguno = True
    return total if alguno else None


def evaluar(viaje: Viaje, salario_mensual: float, hora_entrada: str, dias_teletrabajo: int,
            p: ParametrosCosto) -> Resultado:
    entrada = a_min(hora_entrada)
    salida_sede = entrada + p.horas_en_sede * 60
    idas, vueltas, costos, horas = [], [], [], []
    for dow in DIAS:
        # hora de salida de casa: llegar a tiempo con el tiempo libre + el retraso esperado (1 iteración)
        libre_min = viaje.ruta_ida.duracion_libre_s / 60
        r0 = _retraso_s(viaje.tramos_ida, dow, entrada - libre_min) or 0.0
        ida = _retraso_s(viaje.tramos_ida, dow, entrada - libre_min - r0 / 60)
        vuelta = _retraso_s(viaje.tramos_vuelta, dow, salida_sede)
        if ida is None or vuelta is None:
            continue
        idas.append(ida)
        vueltas.append(vuelta)
        horas.append((ida + vuelta) / 3600)
        costos.append(costo_viaje_q(ida, salario_mensual, p) + costo_viaje_q(vuelta, salario_mensual, p))
    if not costos:
        return Resultado(None, None, None, None)
    dias_viaje_mes = p.dias_habiles_mes * (5 - dias_teletrabajo) / 5
    return Resultado(
        retraso_ida_min=round(mean(idas) / 60, 2),
        retraso_vuelta_min=round(mean(vueltas) / 60, 2),
        horas_mes=round(mean(horas) * dias_viaje_mes, 2),
        costo_mes_q=round(mean(costos) * dias_viaje_mes, 2),
    )
