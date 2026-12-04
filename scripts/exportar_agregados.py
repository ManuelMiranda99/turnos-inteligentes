"""Exporta el PERFIL AGREGADO de retraso desde el proyecto de tráfico (nunca datos crudos de Google).

Lee `data/processed/panel.parquet` del repositorio traffic-analysis-investigation y escribe
`data/agregados/perfil_retraso.parquet` con, por corredor-sentido × día de la semana × franja de 10 min:
    retraso_s (media), p25_s, p75_s, n (número de días observados)
Se descartan franjas con QC fallido (outlier, ruta desviada, respuesta tardía).
Solo se publican estadísticos agregados con n >= MIN_N; ver docs/decisiones.md D-03.

Uso (perfil completo, el que usa la API):
    python scripts/exportar_agregados.py --panel "/ruta/a/traffic-analysis-investigation/data/processed/panel.parquet"

Cortes para validar el ahorro fuera de muestra (F2) sin compartir datos por día:
    # entrenamiento: semanas 1-3, franjas de 10 min
    ... --hasta 2026-11-23 --salida data/agregados/perfil_entrenamiento.parquet
    # prueba: del 24-nov al 4-dic, franjas de 60 min (así cada celda junta >= 3 observaciones)
    ... --desde 2026-11-24 --franja-min 60 --salida data/agregados/perfil_prueba_60min.parquet
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

MIN_N = 3
SALIDA = Path(__file__).resolve().parents[1] / "data/agregados/perfil_retraso.parquet"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", required=True, type=Path)
    ap.add_argument("--desde", default=None, help="primera fecha incluida (YYYY-MM-DD)")
    ap.add_argument("--hasta", default="2026-12-04", help="última fecha incluida (YYYY-MM-DD)")
    ap.add_argument("--franja-min", type=int, default=10, help="tamaño de la franja: 10 (API) o 60 (prueba)")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    args = ap.parse_args()

    df = pd.read_parquet(args.panel)
    df = df[(df["dataset"] == "guatemala") & (df["provider"] == "google")]
    df = df[df["delay_s"].notna() & ~df["qc_outlier"] & ~df["qc_route_drift"] & ~df["qc_late"]]
    df = df[df["date"] <= pd.Timestamp(args.hasta)]
    if args.desde:
        df = df[df["date"] >= pd.Timestamp(args.desde)]
    minuto = df["slot_local"].dt.hour * 60 + df["slot_local"].dt.minute
    df["minuto"] = (minuto // args.franja_min) * args.franja_min
    df["retraso_s"] = df["delay_s"].clip(lower=0)

    agg = (
        df.groupby(["route_id", "dow", "minuto"])["retraso_s"]
        .agg(retraso_s="mean", p25_s=lambda s: s.quantile(0.25), p75_s=lambda s: s.quantile(0.75), n="count")
        .reset_index()
    )
    agg = agg[agg["n"] >= MIN_N].round({"retraso_s": 1, "p25_s": 1, "p75_s": 1})
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    agg.to_parquet(args.salida, index=False)
    print(f"{len(agg)} filas -> {args.salida}")
    print(f"fechas: {df['date'].min():%Y-%m-%d} a {df['date'].max():%Y-%m-%d}; rutas: {agg['route_id'].nunique()}")


if __name__ == "__main__":
    main()
