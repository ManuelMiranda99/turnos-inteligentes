"""Genera config/rutas_demo.json: rutas precalculadas para la empresa demo (F1, tarea 7).

Usa la sede demo (Ficticia Trébol, según el criterio de medir_cobertura.py: mayor costo
total entre las sedes con ≥40% de trabajadores cubiertos) y los 200 trabajadores sintéticos
(semilla 42), igual que medir_cobertura.py. Guarda ida y vuelta por trabajador para que
la demo no dependa de OSRM en vivo y responda rápido.

    OSRM_URL=http://localhost:5001 uv run python scripts/generar_rutas_demo.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "services" / "api"))
os.environ.setdefault("CONFIG_DIR", str(RAIZ / "config"))
os.environ.setdefault("DATA_DIR", str(RAIZ / "data"))

import yaml  # noqa: E402

from app.dominio.generador import generar_trabajadores  # noqa: E402
from app.dominio.rutas import obtener_ruta, limpiar_cache  # noqa: E402

SEDE_DEMO = "Ficticia Trébol"
N = 200
SEMILLA = 42
SALIDA = RAIZ / "config" / "rutas_demo.json"


def _ruta_a_dict(origen, destino, r):
    return {
        "origen": [round(origen[0], 5), round(origen[1], 5)],
        "destino": [round(destino[0], 5), round(destino[1], 5)],
        "distancia_m": round(r.distancia_m, 1),
        "duracion_libre_s": round(r.duracion_libre_s, 1),
        "puntos": [[round(lat, 5), round(lon, 5)] for lat, lon in r.puntos],
        "duraciones_s": [round(d, 3) for d in r.duraciones_s],
    }


def main() -> None:
    cfg = yaml.safe_load((RAIZ / "config" / "empresas_prueba.yaml").read_text(encoding="utf-8"))
    sede = next(e for e in cfg["empresas"] if e["nombre"] == SEDE_DEMO)
    sede_pt = (sede["lat"], sede["lon"])
    trabajadores = generar_trabajadores(N, semilla=SEMILLA)
    limpiar_cache()
    rutas = []
    vistos = set()
    for t in trabajadores:
        casa = (t["lat"], t["lon"])
        for origen, destino in ((casa, sede_pt), (sede_pt, casa)):
            clave = ((round(origen[0], 4), round(origen[1], 4)), (round(destino[0], 4), round(destino[1], 4)))
            if clave in vistos:
                continue
            vistos.add(clave)
            r = obtener_ruta(origen, destino)
            if r.aproximada:
                raise SystemExit("ERROR: la ruta salió aproximada (sin OSRM). Levanta OSRM y define OSRM_URL.")
            rutas.append(_ruta_a_dict(origen, destino, r))
    doc = {
        "meta": {
            "sede_demo": SEDE_DEMO,
            "sede": [sede["lat"], sede["lon"]],
            "n_trabajadores": N,
            "semilla": SEMILLA,
            "n_rutas": len(rutas),
            "fuente": "OSRM + OpenStreetMap (ODbL), precalculadas para la demo",
        },
        "rutas": rutas,
    }
    SALIDA.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    mb = SALIDA.stat().st_size / 1024 / 1024
    print(f"Escrito: {SALIDA} ({len(rutas)} rutas, {mb:.2f} MB)")


if __name__ == "__main__":
    main()
