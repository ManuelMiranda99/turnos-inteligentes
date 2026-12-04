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
    # mismo cálculo con el p25 y el p75 del pronóstico en lugar de la media (rango, F2)
    horas_mes_p25: float | None = None
    horas_mes_p75: float | None = None
    costo_mes_q_p25: float | None = None
    costo_mes_q_p75: float | None = None
    # D-12 (F3): minutos extra que hay que salir antes para llegar a tiempo 3 de cada 4 días (p75 − media,
    # promedio de los días presenciales) y duración del viaje de ida sin tráfico, para dar contexto
    colchon_min: float | None = None
    minutos_libres: float | None = None


def preparar_viaje(casa: tuple[float, float], sede: tuple[float, float]) -> Viaje:
    ida, vuelta = obtener_ruta(casa, sede), obtener_ruta(sede, casa)
    return Viaje(ida, vuelta, tuple(tramos_en_ruta(ida.puntos)), tuple(tramos_en_ruta(vuelta.puntos)))


def _retraso_s(tramos: tuple[Tramo, ...], dow: int, minuto: float, cual: int = 0) -> float | None:
    """Retraso del trayecto; `cual` elige la media (0), el p25 (1) o el p75 (2) del pronóstico."""
    if not tramos:
        return 0.0
    total, alguno = 0.0, False
    for t in tramos:
        r = pronostico.retraso(t.route_id, dow, minuto)
        if r is not None:
            total += t.fraccion * max(0.0, r[cual])
            alguno = True
    return total if alguno else None


def evaluar(viaje: Viaje, salario_mensual: float, hora_entrada: str, dias_teletrabajo: int,
            p: ParametrosCosto) -> Resultado:
    entrada = a_min(hora_entrada)
    salida_sede = entrada + p.horas_en_sede * 60
    libre_min = viaje.ruta_ida.duracion_libre_s / 60
    idas, vueltas, colchones = [], [], []
    horas: dict[int, list[float]] = {0: [], 1: [], 2: []}
    costos: dict[int, list[float]] = {0: [], 1: [], 2: []}
    for dow in DIAS:
        # hora de salida de casa: llegar a tiempo con el tiempo libre + el retraso esperado (1 iteración)
        r0 = _retraso_s(viaje.tramos_ida, dow, entrada - libre_min) or 0.0
        salida_casa = entrada - libre_min - r0 / 60
        if _retraso_s(viaje.tramos_ida, dow, salida_casa) is None or _retraso_s(viaje.tramos_vuelta, dow, salida_sede) is None:
            continue
        for cual in (0, 1, 2):
            ida = _retraso_s(viaje.tramos_ida, dow, salida_casa, cual)
            vuelta = _retraso_s(viaje.tramos_vuelta, dow, salida_sede, cual)
            if cual == 0:
                idas.append(ida)
                vueltas.append(vuelta)
            elif cual == 2:
                colchones.append(max(0.0, ida - idas[-1]))
            horas[cual].append((ida + vuelta) / 3600)
            costos[cual].append(costo_viaje_q(ida, salario_mensual, p) + costo_viaje_q(vuelta, salario_mensual, p))
    if not idas:
        return Resultado(None, None, None, None, minutos_libres=round(libre_min, 1))
    dias_viaje_mes = p.dias_habiles_mes * (5 - dias_teletrabajo) / 5

    def mes(valores: list[float]) -> float:
        return round(mean(valores) * dias_viaje_mes, 2)

    return Resultado(
        retraso_ida_min=round(mean(idas) / 60, 2),
        retraso_vuelta_min=round(mean(vueltas) / 60, 2),
        horas_mes=mes(horas[0]),
        costo_mes_q=mes(costos[0]),
        horas_mes_p25=mes(horas[1]),
        horas_mes_p75=mes(horas[2]),
        costo_mes_q_p25=mes(costos[1]),
        costo_mes_q_p75=mes(costos[2]),
        colchon_min=round(mean(colchones) / 60, 2),
        minutos_libres=round(libre_min, 1),
    )
