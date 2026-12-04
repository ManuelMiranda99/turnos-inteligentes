"""Exporta el PERFIL AGREGADO de retraso desde el proyecto de tráfico (nunca datos crudos de Google).

Lee `data/processed/panel.parquet` del repositorio traffic-analysis-investigation y escribe
`data/agregados/perfil_retraso.parquet` con, por corredor-sentido × día de la semana × franja de 10 min:
    retraso_s (media), p25_s, p75_s, n (número de días observados)
Se descartan franjas con QC fallido (outlier, ruta desviada, respuesta tardía).
Solo se publican estadísticos agregados con n >= MIN_N; ver docs/decisiones.md D-03.

Uso:
    python scripts/exportar_agregados.py --panel "/ruta/a/traffic-analysis-investigation/data/processed/panel.parquet"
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
    ap.add_argument("--hasta", default="2026-12-04", help="última fecha incluida (YYYY-MM-DD)")
    args = ap.parse_args()

    df = pd.read_parquet(args.panel)
    df = df[(df["dataset"] == "guatemala") & (df["provider"] == "google")]
    df = df[df["delay_s"].notna() & ~df["qc_outlier"] & ~df["qc_route_drift"] & ~df["qc_late"]]
    df = df[df["date"] <= pd.Timestamp(args.hasta)]
    df["minuto"] = df["slot_local"].dt.hour * 60 + df["slot_local"].dt.minute
    df["retraso_s"] = df["delay_s"].clip(lower=0)

    agg = (
        df.groupby(["route_id", "dow", "minuto"])["retraso_s"]
        .agg(retraso_s="mean", p25_s=lambda s: s.quantile(0.25), p75_s=lambda s: s.quantile(0.75), n="count")
        .reset_index()
    )
    agg = agg[agg["n"] >= MIN_N].round({"retraso_s": 1, "p25_s": 1, "p75_s": 1})
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    agg.to_parquet(SALIDA, index=False)
    print(f"{len(agg)} filas -> {SALIDA}")
    print(f"fechas: {df['date'].min():%Y-%m-%d} a {df['date'].max():%Y-%m-%d}; rutas: {agg['route_id'].nunique()}")


if __name__ == "__main__":
    main()
