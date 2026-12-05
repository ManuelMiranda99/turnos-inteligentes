"""Valida el umbral y el sentido de cobertura con las 400 rutas reales de la demo (F1, T6).

No necesita OSRM: usa `config/rutas_demo.json` (200 pares ida/vuelta ya calculados con OSRM).
Para cada umbral (60, 90 y 120 m) cuenta cuántos pares detectan al menos un tramo, cuántas
detecciones hay por corredor y si el sentido sale consistente entre la ida y la vuelta.

    uv run python scripts/validar_umbral.py
    uv run python scripts/validar_umbral.py --md   # tabla markdown para docs/cobertura.md

La geometría de los corredores debe ser la recortada (`scripts/construir_geometria.py`): los
loops finales de OSRM inflaban las detecciones de c1/c2/c3 cerca del Trébol y del Obelisco.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "services" / "api"))

from app.dominio.cobertura import tramos_en_ruta  # noqa: E402

RUTAS = RAIZ / "config" / "rutas_demo.json"
UMBRALES = (60, 90, 120)


def pares_ida_vuelta(rutas: list[dict]) -> list[tuple[dict, dict]]:
    """Empareja cada ruta con su vuelta exacta (mismo par origen/destino invertido)."""
    por_par = {(tuple(r["origen"]), tuple(r["destino"])): r for r in rutas}
    vistos: set[tuple[tuple[float, ...], tuple[float, ...]]] = set()
    pares: list[tuple[dict, dict]] = []
    for (origen, destino), ruta in por_par.items():
        if (origen, destino) in vistos or (destino, origen) not in por_par:
            continue
        pares.append((ruta, por_par[(destino, origen)]))
        vistos.add((origen, destino))
        vistos.add((destino, origen))
    return pares


def base(route_id: str) -> str:
    return route_id.rsplit("_", 1)[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Valida umbral y sentido (F1, T6).")
    parser.add_argument("--md", action="store_true", help="imprime tablas markdown")
    args = parser.parse_args()

    datos = json.loads(RUTAS.read_text(encoding="utf-8"))
    rutas = datos["rutas"]
    pares = pares_ida_vuelta(rutas)
    if not pares:
        raise SystemExit(f"Sin pares ida/vuelta en {RUTAS}")

    print(f"Rutas: {len(rutas)} ({len(pares)} pares ida/vuelta) de {RUTAS.name}")
    print(f"Sede de la demo: {datos.get('meta', {}).get('sede_demo', '?')}")
    print()

    if args.md:
        print("| Umbral | Pares con ≥1 tramo | Detecciones |")
        print("|---:|---:|---:|")
    for umbral in UMBRALES:
        con_tramo = 0
        detecciones = 0
        por_corredor: Counter[str] = Counter()
        for ida, vuelta in pares:
            ti = tramos_en_ruta(ida["puntos"], umbral_m=umbral)
            tv = tramos_en_ruta(vuelta["puntos"], umbral_m=umbral)
            con_tramo += bool(ti or tv)
            detecciones += len(ti) + len(tv)
            for t in ti + tv:
                por_corredor[t.route_id] += 1
        if args.md:
            print(f"| {umbral} m | {con_tramo}/{len(pares)} | {detecciones} |")
        else:
            print(f"Umbral {umbral:3d} m: {con_tramo:3d}/{len(pares)} pares con tramo, "
                  f"{detecciones:3d} detecciones")
            for rid, n in sorted(por_corredor.items()):
                print(f"    {rid:35} {n:3d}")

    # Sentido: en cada par, la ida y la vuelta deben salir en sentidos opuestos.
    comunes = correctos = invertidos = 0
    ejemplos: list[tuple[str, str, str]] = []
    for ida, vuelta in pares:
        ti = {base(t.route_id): t for t in tramos_en_ruta(ida["puntos"], umbral_m=120)}
        tv = {base(t.route_id): t for t in tramos_en_ruta(vuelta["puntos"], umbral_m=120)}
        for cid in sorted(set(ti) & set(tv)):
            comunes += 1
            si = ti[cid].route_id.endswith("_entrada")
            sv = tv[cid].route_id.endswith("_entrada")
            if si != sv:
                correctos += 1
            else:
                invertidos += 1
                if len(ejemplos) < 5:
                    ejemplos.append((cid, ti[cid].route_id, tv[cid].route_id))

    # Detecciones que solo aparecen al subir de 90 a 120 m (posibles calles paralelas).
    solo_120 = 0
    for ida, vuelta in pares:
        for ruta in (ida, vuelta):
            t90 = {t.route_id for t in tramos_en_ruta(ruta["puntos"], umbral_m=90)}
            t120 = {t.route_id for t in tramos_en_ruta(ruta["puntos"], umbral_m=120)}
            solo_120 += len(t120 - t90)

    print()
    print(f"Sentido (120 m): {comunes} pares con corredor común; "
          f"{correctos} consistentes, {invertidos} invertidos.")
    print(f"Detecciones que solo aparecen con 120 m (no con 90 m): {solo_120}.")
    for cid, a, b in ejemplos:
        print(f"  invertido: {cid}: ida={a}, vuelta={b}")
    if invertidos or solo_120:
        print("Revisar a ojo; el umbral o la geometría podrían necesitar ajuste.")


if __name__ == "__main__":
    main()
