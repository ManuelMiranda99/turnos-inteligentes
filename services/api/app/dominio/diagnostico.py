"""Cálculo de horas perdidas y costo por trabajador, y evaluación de una asignación de horarios.

Supuestos del esqueleto (ver docs/limitaciones.md):
- La empresa es pequeña frente al flujo de la ciudad: cambiar sus horarios NO cambia el tráfico.
- Se usa el retraso de la franja de salida de casa (ida) y de salida de la sede (vuelta) para TODO el
  trayecto, ponderado por la fracción de cada corredor recorrida. El retraso fuera de los corredores
  medidos no se conoce y se toma como 0 (subestima).
- Lunes a viernes; los días de teletrabajo no tienen costo de viaje y son los de más retraso para cada persona.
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
    # horas de viaje sin tráfico al mes (ida + vuelta en los días presenciales): lo que ahorra el teletrabajo
    # aunque la ruta no pase por corredores medidos (F3)
    horas_viaje_mes: float | None = None
    dias_en_casa: tuple[int, ...] = ()     # días de teletrabajo elegidos (0 = lunes): los de más retraso


def preparar_viaje(casa: tuple[float, float], sede: tuple[float, float]) -> Viaje:
    ida, vuelta = obtener_ruta(casa, sede), obtener_ruta(sede, casa)
    return Viaje(ida, vuelta, tuple(tramos_en_ruta(ida.puntos)), tuple(tramos_en_ruta(vuelta.puntos)))


def _retraso_s(tramos: tuple[Tramo, ...], dow: int, minuto_salida: float, cual: int = 0) -> float | None:
    """Retraso del trayecto consultando cada corredor a la hora estimada de llegada (F1, reemplaza D-13).

    `minuto_salida` es la hora de salida del origen (casa o sede). Cada tramo se consulta en
    `minuto_salida + offset_libre_s/60 + retraso_acumulado/60`, en orden de aparición en la ruta:
    un trabajador que entra a un corredor 35 min después de salir usa el retraso de esa hora.
    `cual` elige la media (0), el p25 (1) o el p75 (2) del pronóstico.
    """
    if not tramos:
        return 0.0
    total, acumulado_s, alguno = 0.0, 0.0, False
    for t in sorted(tramos, key=lambda x: x.idx_inicio):
        minuto_llegada = minuto_salida + t.offset_libre_s / 60 + acumulado_s / 60
        r = pronostico.retraso(t.route_id, dow, minuto_llegada)
        if r is not None:
            delay = t.fraccion * max(0.0, r[cual])
            total += delay
            acumulado_s += delay
            alguno = True
    return total if alguno else None


def evaluar(viaje: Viaje, salario_mensual: float, hora_entrada: str, dias_teletrabajo: int,
            p: ParametrosCosto) -> Resultado:
    """Horas, costo y colchón al mes. Con `dias_teletrabajo` = k, la persona se queda en casa los k días
    de la semana en que su viaje tiene más horas de tráfico (F3) y viaja los demás."""
    entrada = a_min(hora_entrada)
    salida_sede = entrada + p.horas_en_sede * 60
    libre_min = viaje.ruta_ida.duracion_libre_s / 60
    k = max(0, min(5, dias_teletrabajo))
    dias_viaje_mes = p.dias_habiles_mes * (5 - k) / 5
    horas_viaje_mes = round((viaje.ruta_ida.duracion_libre_s + viaje.ruta_vuelta.duracion_libre_s) / 3600
                            * dias_viaje_mes, 2)
    # por día con dato: (ida_s, vuelta_s, colchón_s, horas[media, p25, p75], costo[media, p25, p75])
    por_dia: dict[int, tuple[float, float, float, list[float], list[float]]] = {}
    for dow in DIAS:
        # hora de salida de casa: llegar a tiempo con el tiempo libre + el retraso esperado (1 iteración)
        r0 = _retraso_s(viaje.tramos_ida, dow, entrada - libre_min) or 0.0
        salida_casa = entrada - libre_min - r0 / 60
        if _retraso_s(viaje.tramos_ida, dow, salida_casa) is None or _retraso_s(viaje.tramos_vuelta, dow, salida_sede) is None:
            continue
        idas = [_retraso_s(viaje.tramos_ida, dow, salida_casa, c) for c in (0, 1, 2)]
        vueltas = [_retraso_s(viaje.tramos_vuelta, dow, salida_sede, c) for c in (0, 1, 2)]
        por_dia[dow] = (
            idas[0], vueltas[0], max(0.0, idas[2] - idas[0]),
            [(i + v) / 3600 for i, v in zip(idas, vueltas)],
            [costo_viaje_q(i, salario_mensual, p) + costo_viaje_q(v, salario_mensual, p) for i, v in zip(idas, vueltas)],
        )
    if not por_dia:
        return Resultado(None, None, None, None, minutos_libres=round(libre_min, 1),
                         horas_viaje_mes=horas_viaje_mes)
    # teletrabajo en los días más caros para esta persona (en horas, D-20). Si hubiera menos de k días con dato,
    # los días en casa sin dato no se pueden elegir y `dias_viaje_mes` (5 − k) igual los descuenta. Hoy no pasa:
    # sin dato en un día solo ocurre fuera de 05:00–20:50, y entonces no hay dato ningún día.
    en_casa = tuple(sorted(sorted(por_dia, key=lambda d: (-por_dia[d][3][0], d))[:k]))
    viaja = [v for d, v in por_dia.items() if d not in en_casa]

    def mes(i: int, cual: int) -> float:
        return round(mean(v[i][cual] for v in viaja) * dias_viaje_mes, 2) if viaja else 0.0

    referencia = viaja or list(por_dia.values())   # retrasos para mostrar aunque no viaje ningún día con dato
    return Resultado(
        retraso_ida_min=round(mean(v[0] for v in referencia) / 60, 2),
        retraso_vuelta_min=round(mean(v[1] for v in referencia) / 60, 2),
        horas_mes=mes(3, 0),
        costo_mes_q=mes(4, 0),
        horas_mes_p25=mes(3, 1),
        horas_mes_p75=mes(3, 2),
        costo_mes_q_p25=mes(4, 1),
        costo_mes_q_p75=mes(4, 2),
        colchon_min=round(mean(v[2] for v in viaja) / 60, 2) if viaja else None,
        minutos_libres=round(libre_min, 1),
        horas_viaje_mes=horas_viaje_mes,
        dias_en_casa=en_casa,
    )
