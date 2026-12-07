"""Mide cobertura por coordenadas para las sedes de prueba (F1, tarea 5).

Para cada sede de config/empresas_prueba.yaml genera N trabajadores sintéticos (semilla fija),
calcula su ruta casa<->sede y reporta:
- % de trabajadores con al menos un tramo cubierto
- fracción media del viaje (distancia) dentro de corredores
- % del costo que viene de cada corredor (del total con cobertura)

    OSRM_URL=http://localhost:5001 uv run python scripts/medir_cobertura.py

Escribe la tabla en docs/cobertura.md. Requiere OSRM y el perfil de retraso (seed/).
Al reescribir el archivo conserva las secciones que van después de "## Geometría de corredores
(T3)" (geometría, calibración de umbral y medición de OSRM), que no se generan aquí.

Criterio de sede demo (T5): entre las sedes con ≥40% de trabajadores cubiertos, la de mayor
costo total mensual (Q). El corte de 40% evita elegir una sede con poco costo pero también
poca cobertura; dentro de las elegibles manda el costo, que es lo que la demo debe mostrar.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "services" / "api"))
os.environ.setdefault("CONFIG_DIR", str(RAIZ / "config"))
os.environ.setdefault("DATA_DIR", str(RAIZ / "data"))

import yaml  # noqa: E402

from app.dominio.cobertura import tramos_en_ruta  # noqa: E402
from app.dominio.costo import ParametrosCosto  # noqa: E402
from app.dominio.diagnostico import evaluar, preparar_viaje  # noqa: E402
from app.dominio.generador import generar_trabajadores  # noqa: E402

N = 200
SEMILLA = 42
SALIDA = RAIZ / "docs" / "cobertura.md"


def medir_sede(nombre: str, lat: float, lon: float, trabajadores: list[dict]) -> dict:
    p = ParametrosCosto.desde_config()
    con_cobertura = 0
    fracciones = []
    costo_por_corredor: dict[str, float] = {}
    costo_total = 0.0
    for t in trabajadores:
        viaje = preparar_viaje((t["lat"], t["lon"]), (lat, lon))
        tramos = list(viaje.tramos_ida) + list(viaje.tramos_vuelta)
        if tramos:
            con_cobertura += 1
        # fracción media del viaje (distancia) dentro de corredores: promedio ida/vuelta
        frac_ida = sum(x.fraccion for x in viaje.tramos_ida)
        frac_vuelta = sum(x.fraccion for x in viaje.tramos_vuelta)
        fracciones.append((frac_ida + frac_vuelta) / 2)
        # costo por corredor (usa evaluar para repartir por tramo con el pronóstico)
        r = evaluar(viaje, t["salario_mensual"], t["hora_entrada"], 0, p)
        costo_t = r.costo_mes_q or 0.0
        costo_total += costo_t
        # repartir el costo del trabajador entre sus tramos según fracción*retraso aproximado via proporción de fracción
        # (aproximación transparente: peso = fraccion del tramo sobre la suma de fracciones del viaje)
        peso_total = sum(x.fraccion for x in tramos)
        if peso_total > 0 and costo_t > 0:
            for x in tramos:
                base = x.route_id.rsplit("_", 1)[0]  # corredor base
                costo_por_corredor[base] = costo_por_corredor.get(base, 0.0) + costo_t * (x.fraccion / peso_total)
    n = len(trabajadores)
    pct_cob = 100 * con_cobertura / n
    frac_media = 100 * sum(fracciones) / n
    reparto = {k: (100 * v / costo_total if costo_total else 0.0) for k, v in sorted(costo_por_corredor.items(), key=lambda kv: -kv[1])}
    return {
        "nombre": nombre, "n": n, "pct_cobertura": pct_cob, "con_cobertura": con_cobertura,
        "frac_media_pct": frac_media, "costo_total_q": costo_total, "reparto": reparto,
    }


def main() -> None:
    cfg = yaml.safe_load((RAIZ / "config" / "empresas_prueba.yaml").read_text(encoding="utf-8"))
    trabajadores = generar_trabajadores(N, semilla=SEMILLA)
    filas = []
    for e in cfg["empresas"]:
        filas.append(medir_sede(e["nombre"], e["lat"], e["lon"], trabajadores))

    filas_ord = sorted(filas, key=lambda x: (-x["pct_cobertura"], -x["frac_media_pct"]))
    # Criterio de sede demo (T5): mayor costo entre las de cobertura ≥40% (ver docstring).
    elegibles = [f for f in filas if f["pct_cobertura"] >= 40] or filas
    fila_demo = max(elegibles, key=lambda x: x["costo_total_q"])
    demo = fila_demo["nombre"]
    # segunda sede con poca cobertura (la de menor cobertura, distinta a demo)
    baja = sorted(filas, key=lambda x: (x["pct_cobertura"], x["frac_media_pct"]))[0]["nombre"]
    if baja == demo and len(filas) > 1:
        baja = sorted(filas, key=lambda x: (x["pct_cobertura"], x["frac_media_pct"]))[1]["nombre"]

    lineas = []
    lineas.append("# Cobertura por sede (F1)")
    lineas.append("")
    lineas.append(f"Medición con {N} trabajadores sintéticos (semilla {SEMILLA}, `generador.generar_trabajadores`) por sede, ")
    lineas.append("rutas por OSRM (OpenStreetMap) y pronóstico del perfil (`seed/`).")
    lineas.append("Un trabajador cuenta como \"cubierto\" si al menos un tramo de su ida o vuelta pasa por un corredor medido.")
    lineas.append("La fracción es la distancia del viaje dentro de corredores (promedio ida/vuelta).")
    lineas.append("")
    lineas.append("| Sede | % trabajadores con ≥1 tramo cubierto | Fracción media del viaje en corredores | Costo total mes (Q) | Corredor que más aporta (% del costo) |")
    lineas.append("|---|---:|---:|---:|---|")
    for f in filas_ord:
        top = next(iter(f["reparto"].items()), None)
        top_s = f"{top[0]} ({top[1]:.0f}%)" if top else "—"
        marca = ""
        if f["nombre"] == demo:
            marca = " **(demo)**"
        elif f["nombre"] == baja:
            marca = " **(baja cobertura)**"
        lineas.append(f"| {f['nombre']}{marca} | {f['pct_cobertura']:.1f}% ({f['con_cobertura']}/{f['n']}) | {f['frac_media_pct']:.1f}% | {f['costo_total_q']:.0f} | {top_s} |")
    lineas.append("")
    lineas.append("## Reparto por corredor (% del costo con cobertura)")
    lineas.append("")
    for f in filas_ord:
        if not f["reparto"]:
            continue
        partes = ", ".join(f"{k}: {v:.0f}%" for k, v in f["reparto"].items())
        lineas.append(f"- **{f['nombre']}**: {partes}")
    lineas.append("")
    lineas.append("## Elección")
    lineas.append("")
    lineas.append(f"- **Sede demo:** {demo} (criterio: mayor costo total mensual entre las sedes con ≥40% de trabajadores cubiertos; Q{fila_demo['costo_total_q']:.0f}/mes, {fila_demo['pct_cobertura']:.1f}% de trabajadores, {fila_demo['frac_media_pct']:.1f}% de la distancia).")
    lineas.append(f"- **Sede con poca cobertura (para mostrar la limitación):** {baja}.")
    lineas.append("")
    lineas.append("> Nota: la cobertura depende de que los corredores medidos (Roosevelt, C. a El Salvador, Aguilar Batres, Petapa, CA-9 Norte)")
    lineas.append("> coincidan con las rutas reales desde cada zona residencial. Las sedes son ficticias (D-01).")
    lineas.append("> Rutas calculadas con OSRM sobre OpenStreetMap (© OpenStreetMap contributors, ODbL).")

    # Conservar las secciones posteriores (T3, T6, T2), que se mantienen a mano.
    cola = ""
    marca = "## Geometría de corredores (T3)"
    if SALIDA.exists():
        texto = SALIDA.read_text(encoding="utf-8")
        if marca in texto:
            cola = "\n" + texto[texto.index(marca):]

    SALIDA.write_text("\n".join(lineas) + "\n" + cola, encoding="utf-8")
    print(f"Escrito: {SALIDA}")
    print(f"Demo: {demo} | Baja cobertura: {baja}")
    for f in filas_ord:
        print(f"  - {f['nombre']}: {f['pct_cobertura']:.1f}% cubiertos, frac {f['frac_media_pct']:.1f}%, Q{f['costo_total_q']:.0f}")


if __name__ == "__main__":
    main()
