"""Genera config/corredores_geometria.json pidiendo la ruta real a OSRM (F1, tarea 3).

Usa los corredores semilla (config/corredores_semillas.yaml): origen -> via* -> destino.
Guarda la polilínea (lat, lon) por corredor y una tabla con la distancia OSRM para
compararla con la longitud medida en el proyecto de tráfico.

    OSRM_URL=http://localhost:5001 /tmp/opencode/venv-ti/bin/python scripts/construir_geometria.py

Corre con OSRM arriba (docker compose up osrm). No usa Google (D-02).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx
import yaml

RAIZ = Path(__file__).resolve().parents[1]
SEMILLAS = RAIZ / "config" / "corredores_semillas.yaml"
SALIDA = RAIZ / "config" / "corredores_geometria.json"
OSRM = os.getenv("OSRM_URL", "http://localhost:5001").rstrip("/")


def pedir_ruta(puntos: list[tuple[float, float]]) -> dict:
    coords = ";".join(f"{lon},{lat}" for lat, lon in puntos)
    r = httpx.get(f"{OSRM}/route/v1/driving/{coords}",
                  params={"overview": "full", "geometries": "geojson"}, timeout=30)
    r.raise_for_status()
    data = r.json()
    if data.get("code") != "Ok" or not data.get("routes"):
        raise RuntimeError(f"OSRM sin ruta: {data}")
    ruta = data["routes"][0]
    puntos_ruta = [(lat, lon) for lon, lat in ruta["geometry"]["coordinates"]]
    return {"puntos": puntos_ruta, "distancia_m": ruta["distance"], "duracion_s": ruta["duration"]}


def main() -> None:
    cfg = yaml.safe_load(SEMILLAS.read_text(encoding="utf-8"))
    corredores = []
    print(f"OSRM: {OSRM}")
    print(f"{'corredor':35} {'km OSRM':>8} {'min':>6}  puntos")
    print("-" * 65)
    for c in cfg["corredores"]:
        linea = [tuple(c["origen"])] + [tuple(v) for v in c.get("via", [])] + [tuple(c["destino"])]
        ruta = pedir_ruta(linea)
        corredores.append({
            "id": c["id"],
            "nombre": c["nombre"],
            "puntos": ruta["puntos"],
            "distancia_m": round(ruta["distancia_m"], 1),
        })
        print(f"{c['id']:35} {ruta['distancia_m']/1000:8.2f} {ruta['duracion_s']/60:6.1f}  {len(ruta['puntos'])}")
    SALIDA.write_text(json.dumps({"fuente": "OSRM + OpenStreetMap (ODbL)", "corredores": corredores},
                                 ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nEscrito: {SALIDA}")
    print("Revisar a ojo sobre mapa y comparar con la longitud medida del proyecto de tráfico (<10%).")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
