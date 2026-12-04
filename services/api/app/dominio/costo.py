"""Costo del tiempo perdido en congestión (método del proyecto de tráfico, config/costo.yaml).

    H        = max(0, retraso_s) / 3600
    C_tiempo = H * fraccion_valor_tiempo * salario_hora          (el tiempo es de cada persona)
    C_comb   = H * consumo_congestion_gal_h * precio_galon_q / ocupacion   (el combustible se comparte)
"""

from __future__ import annotations

from dataclasses import dataclass

from app.config import cargar_yaml


@dataclass(frozen=True)
class ParametrosCosto:
    horas_trabajadas_mes: float
    fraccion_valor_tiempo: float
    precio_galon_q: float
    consumo_gal_h: float
    ocupacion: float
    dias_habiles_mes: int
    horas_en_sede: float

    @classmethod
    def desde_config(cls) -> ParametrosCosto:
        c = cargar_yaml("costo.yaml")
        return cls(
            horas_trabajadas_mes=c["salario"]["horas_trabajadas_mes"],
            fraccion_valor_tiempo=c["valor_del_tiempo"]["fraccion"],
            precio_galon_q=c["combustible"]["precio_galon_q"],
            consumo_gal_h=c["combustible"]["consumo_congestion_gal_h"],
            ocupacion=c["viaje"]["ocupacion_personas_vehiculo"],
            dias_habiles_mes=c["viaje"]["dias_habiles_mes"],
            horas_en_sede=c["jornada"]["horas_en_sede"],
        )


def costo_viaje_q(retraso_s: float, salario_mensual: float, p: ParametrosCosto) -> float:
    h = max(0.0, retraso_s) / 3600
    salario_hora = salario_mensual / p.horas_trabajadas_mes
    return h * p.fraccion_valor_tiempo * salario_hora + h * p.consumo_gal_h * p.precio_galon_q / p.ocupacion
