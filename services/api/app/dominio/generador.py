"""Generador de trabajadores de prueba (sintéticos y reproducibles con `semilla`)."""

from __future__ import annotations

import math

import numpy as np

from app.config import cargar_yaml
from app.dominio.tiempo import a_hhmm, a_min

HORAS_ENTRADA = ["07:00", "07:30", "08:00", "08:30"]
PESOS_HORA = [0.25, 0.25, 0.35, 0.15]
AREAS = ["Operaciones", "Ventas", "Administración", "Tecnología"]
PESOS_AREA = [0.4, 0.25, 0.2, 0.15]
SIGMA_SALARIO = 0.35


def punto_en_zona(z: dict, u_radio: float, u_angulo: float) -> tuple[float, float]:
    """Punto uniforme dentro del círculo de `radio_km` alrededor del centroide de la zona (u_* en [0, 1))."""
    r = z["radio_km"] * math.sqrt(u_radio)
    ang = u_angulo * 2 * math.pi
    lat = z["lat"] + (r / 111.0) * math.sin(ang)
    lon = z["lon"] + (r / (111.0 * math.cos(math.radians(z["lat"])))) * math.cos(ang)
    return lat, lon


def generar_trabajadores(n: int, semilla: int = 42) -> list[dict]:
    rng = np.random.default_rng(semilla)
    zonas = cargar_yaml("zonas.yaml")["zonas"]
    pesos = np.array([z["peso"] for z in zonas], dtype=float)
    pesos /= pesos.sum()
    trabajadores = []
    for i in range(n):
        z = zonas[rng.choice(len(zonas), p=pesos)]
        lat, lon = punto_en_zona(z, rng.random(), rng.random())
        entrada = str(rng.choice(HORAS_ENTRADA, p=PESOS_HORA))
        flexible = rng.random() < 0.6
        ini, fin = (a_hhmm(a_min(entrada) - 60), a_hhmm(a_min(entrada) + 60)) if flexible else (entrada, entrada)
        tele = bool(rng.random() < 0.4)
        trabajadores.append(
            {
                "codigo": f"T{i + 1:04d}",
                "zona": z["nombre"],
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "salario_mensual": round(float(z["salario_mediana_q"] * rng.lognormal(0, SIGMA_SALARIO)), -1),
                "hora_entrada": entrada,
                "ventana_inicio": ini,
                "ventana_fin": fin,
                "puede_teletrabajar": tele,
                "dias_teletrabajo_max": (dmax := int(rng.choice([1, 2])) if tele else 0),
                # línea base (F3): quien puede 2 días hoy ya teletrabaja 1. Sin sorteo extra para no cambiar
                # las plantillas de F2 (misma semilla = mismos trabajadores)
                "dias_teletrabajo_actuales": 1 if dmax == 2 else 0,
                "area": str(rng.choice(AREAS, p=PESOS_AREA)),
            }
        )
    return trabajadores
