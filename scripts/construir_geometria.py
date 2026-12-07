"""Genera config/corredores_geometria.json pidiendo la ruta real a OSRM (F1, tarea 3).

Usa los corredores semilla (config/corredores_semillas.yaml): origen -> via* -> destino.
Guarda la polilínea (lat, lon) por corredor y una tabla con la distancia para compararla con
la longitud medida en el proyecto de tráfico.

    OSRM_URL=http://localhost:5001 uv run python scripts/construir_geometria.py
    uv run python scripts/construir_geometria.py --solo-recortar   # limpia un JSON ya generado

OSRM a veces termina la ruta dando una vuelta en U para alcanzar el destino (por ejemplo, en el
Trébol o el Obelisco). Esos 500–900 m finales no son parte del corredor y, con el umbral de 120 m,
hacían que cualquier viaje que terminara cerca contara como que pasó por Roosevelt. `recortar_loop`
corta en el primer punto más cercano al destino antes de ese retorno; `--solo-recortar` aplica el
mismo corte a un JSON existente sin necesidad de OSRM.

No usa Google (D-02). Corre con OSRM arriba (`docker compose up osrm`).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import httpx
import yaml

RAIZ = Path(__file__).resolve().parents[1]
SEMILLAS = RAIZ / "config" / "corredores_semillas.yaml"
SALIDA = RAIZ / "config" / "corredores_geometria.json"
OSRM = os.getenv("OSRM_URL", "http://localhost:5001").rstrip("/")

# Un loop cuenta si el punto más cercano al destino queda a menos de RADIO_LOOP_M, luego se aleja
# al menos SUBIDA_LOOP × esa distancia (o SALTO_LOOP_M) y finalmente vuelve. Así no se recortan
# curvas normales ni aproximaciones legítimas.
RADIO_LOOP_M = 500.0
SUBIDA_LOOP = 1.3
SALTO_LOOP_M = 80.0


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    radio = 6_371_000.0
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radio * math.asin(math.sqrt(h))


def distancia_polilinea_m(puntos: list[tuple[float, float]]) -> float:
    return sum(haversine_m(tuple(a), tuple(b)) for a, b in zip(puntos, puntos[1:]))


def recortar_loop(puntos: list[tuple[float, float]], destino: tuple[float, float]) -> tuple[list[tuple[float, float]], float]:
    """Quita la vuelta en U final de OSRM. Devuelve (puntos, metros_recortados)."""
    if len(puntos) < 3:
        return puntos, 0.0
    dist = [haversine_m(tuple(p), destino) for p in puntos]
    for i in range(1, len(dist) - 1):
        if dist[i] <= dist[i - 1] and dist[i] < dist[i + 1] and dist[i] <= RADIO_LOOP_M:
            if max(dist[i + 1:]) > max(dist[i] * SUBIDA_LOOP, dist[i] + SALTO_LOOP_M):
                recortados = puntos[: i + 1]
                return recortados, distancia_polilinea_m(puntos) - distancia_polilinea_m(recortados)
    return puntos, 0.0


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


def limpiar(corredor: dict, destino: tuple[float, float]) -> dict:
    """Recorta el loop final y recalcula la distancia de la polilínea recortada."""
    puntos = [tuple(p) for p in corredor["puntos"]]
    distancia_osrm = corredor.get("distancia_osrm_m") or distancia_polilinea_m(puntos)
    limpios, recortado_m = recortar_loop(puntos, destino)
    corredor["puntos"] = limpios
    corredor["distancia_m"] = round(distancia_polilinea_m(limpios), 1)
    corredor["distancia_osrm_m"] = round(distancia_osrm, 1)
    if recortado_m > 0:
        corredor["loop_recortado_m"] = round(recortado_m, 1)
    else:
        corredor.pop("loop_recortado_m", None)
    return corredor


def main() -> None:
    parser = argparse.ArgumentParser(description="Geometría de corredores con OSRM (F1, tarea 3).")
    parser.add_argument("--solo-recortar", action="store_true",
                        help="no llama a OSRM: recorta los loops del JSON existente")
    args = parser.parse_args()

    cfg = yaml.safe_load(SEMILLAS.read_text(encoding="utf-8"))
    destinos = {c["id"]: tuple(c["destino"]) for c in cfg["corredores"]}

    if args.solo_recortar:
        datos = json.loads(SALIDA.read_text(encoding="utf-8"))
        corredores = datos["corredores"]
        print(f"Recortando loops de {SALIDA} (sin OSRM)")
    else:
        corredores = []
        print(f"OSRM: {OSRM}")
        for c in cfg["corredores"]:
            linea = [tuple(c["origen"])] + [tuple(v) for v in c.get("via", [])] + [tuple(c["destino"])]
            ruta = pedir_ruta(linea)
            corredores.append({
                "id": c["id"],
                "nombre": c["nombre"],
                "puntos": ruta["puntos"],
                "distancia_m": round(ruta["distancia_m"], 1),
            })
        datos = {"fuente": "OSRM + OpenStreetMap (ODbL)", "corredores": corredores}

    print(f"{'corredor':35} {'km OSRM':>8} {'km limpio':>9} {'loop m':>7}  puntos")
    print("-" * 75)
    for c in datos["corredores"]:
        antes_km = (c.get("distancia_osrm_m") or c["distancia_m"]) / 1000
        limpiar(c, destinos[c["id"]])
        print(f"{c['id']:35} {antes_km:8.2f} {c['distancia_m']/1000:9.2f} "
              f"{c.get('loop_recortado_m', 0):7.0f}  {len(c['puntos'])}")

    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nEscrito: {SALIDA}")
    print("Revisar a ojo sobre mapa y comparar con la longitud medida del proyecto de tráfico (<10%).")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
