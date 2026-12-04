"""Estimadores del perfil típico de retraso (F2).

Entrada y salida: un DataFrame con las columnas del perfil agregado
    route_id, dow (0 = lunes), minuto (hora×60+min, múltiplo de 10), retraso_s, p25_s, p75_s, n
Solo trabaja con agregados (D-03): cada celda de entrada ya resume ≥ 3 observaciones.

| Id | Estimador            | Idea                                                                   |
|----|----------------------|------------------------------------------------------------------------|
| E0 | crudo                | Media por celda, sin imputar (línea base: lo que usa la API hoy)       |
| E1 | suavizado            | Media móvil centrada ±`ventana_min`, ponderada por n, por corredor/día |
| E2 | agrupado             | Junta los días de cada grupo (por defecto lun | mar–jue | vie) y luego E1 |
| E3 | armonicos            | Regresión de Fourier en la hora + efecto del grupo de días, por corredor |
| E4 | ha_hora              | HA-principal del proyecto de tráfico (traffic_gt/analysis/models/baseline.py): |
|    |                      | media ruta × día × HORA; huecos con ruta × franja (todos los días) y luego ruta |

E1–E4 rellenan TODAS las franjas lun–vie 05:00–20:50 (ver `_rellenar`), recortan a 0 los negativos y
garantizan p25 ≤ media ≤ p75. `n` = observaciones de entrenamiento detrás de cada estimación.

Uso como biblioteca (F5 lo llama desde el DAG):
    from modelos_perfil import entrenar
    modelo = entrenar(pd.read_parquet("data/agregados/perfil_retraso.parquet"), "agrupado")

Uso desde la terminal (escribe el parquet que lee la API):
    uv run python scripts/modelos_perfil.py --estimador E1 --ventana-min 10 --copiar-seed \
        --entrada data/agregados/perfil_retraso.parquet --salida data/agregados/pronostico_modelo.parquet
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

COLUMNAS = ["route_id", "dow", "minuto", "retraso_s", "p25_s", "p75_s", "n"]
VALORES = ["retraso_s", "p25_s", "p75_s"]
MINUTOS = np.arange(5 * 60, 20 * 60 + 50 + 1, 10)        # 05:00 … 20:50 (96 franjas)
DIAS = range(5)                                          # lunes a viernes
GRUPOS_DEFECTO: tuple[tuple[int, ...], ...] = ((0,), (1, 2, 3), (4,))
HUECO_INTERPOLABLE = 6                                   # franjas (60 min) que se interpolan en el tiempo


def _malla(rutas) -> pd.MultiIndex:
    return pd.MultiIndex.from_product([sorted(rutas), DIAS, MINUTOS], names=["route_id", "dow", "minuto"])


def _limpiar(perfil: pd.DataFrame) -> pd.DataFrame:
    df = perfil[COLUMNAS].copy()
    df["dow"] = df.dow.astype(int)
    df["minuto"] = df.minuto.astype(int)
    df[VALORES] = df[VALORES].clip(lower=0)
    return df[df.dow.isin(DIAS) & df.minuto.isin(MINUTOS)]


def _suavizar_serie(valores: np.ndarray, pesos: np.ndarray, mitad: int) -> tuple[np.ndarray, np.ndarray]:
    """Media móvil ponderada de una serie con huecos (pesos 0). Devuelve (valores, suma de pesos)."""
    nucleo = np.ones(2 * mitad + 1)
    pv = np.convolve(np.nan_to_num(valores) * pesos, nucleo, mode="same")
    pw = np.convolve(pesos, nucleo, mode="same")
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(pw > 0, pv / pw, np.nan), pw


def _suavizar(df: pd.DataFrame, ventana_min: int, grupos) -> pd.DataFrame:
    """E1/E2: junta los días de cada grupo (media ponderada por n) y suaviza ±ventana_min en el tiempo."""
    mitad = ventana_min // 10
    ancho = df.set_index(["route_id", "dow", "minuto"]).reindex(_malla(df.route_id.unique()))
    filas = []
    for route_id in sorted(df.route_id.unique()):
        for grupo in grupos:
            sub = ancho.loc[(route_id, list(grupo)), :]
            n = sub["n"].fillna(0).to_numpy().reshape(len(grupo), len(MINUTOS))
            n_total = n.sum(axis=0)
            res = {}
            for col in VALORES:
                v = sub[col].to_numpy().reshape(len(grupo), len(MINUTOS))
                with np.errstate(invalid="ignore", divide="ignore"):
                    junto = np.where(n_total > 0, np.nansum(v * n, axis=0) / n_total, np.nan)
                res[col], peso = _suavizar_serie(junto, n_total, mitad)
            for dow in grupo:
                filas.append(pd.DataFrame({"route_id": route_id, "dow": dow, "minuto": MINUTOS,
                                           **res, "n": peso}))
    return pd.concat(filas, ignore_index=True)


def _armonicos(df: pd.DataFrame, k: int, grupos) -> pd.DataFrame:
    """E3: por corredor, mínimos cuadrados ponderados con senos/cosenos de la hora + efecto del grupo de días."""
    grupo_de = {d: i for i, g in enumerate(grupos) for d in g}

    def diseno(minutos: np.ndarray, dows: np.ndarray) -> np.ndarray:
        t = 2 * np.pi * minutos / (24 * 60)
        cols = [np.sin(j * t) for j in range(1, k + 1)] + [np.cos(j * t) for j in range(1, k + 1)]
        cols += [(np.vectorize(grupo_de.get)(dows) == i).astype(float) for i in range(len(grupos))]
        return np.column_stack(cols)

    filas = []
    malla = _malla(df.route_id.unique()).to_frame(index=False)
    for route_id, sub in df.groupby("route_id"):
        destino = malla[malla.route_id == route_id]
        x = diseno(sub.minuto.to_numpy(), sub.dow.to_numpy())
        xd = diseno(destino.minuto.to_numpy(), destino.dow.to_numpy())
        w = np.sqrt(sub.n.to_numpy(dtype=float))[:, None]
        res = {}
        for col in VALORES:
            coef, *_ = np.linalg.lstsq(x * w, sub[col].to_numpy() * w[:, 0], rcond=None)
            res[col] = xd @ coef
        # columnas de grupos sin datos quedan en 0 (lstsq de norma mínima): se marcan como faltantes
        n_grupo = sub.assign(g=sub.dow.map(grupo_de)).groupby("g").n.sum()
        n_dest = destino.dow.map(grupo_de).map(n_grupo).to_numpy(dtype=float)
        out = destino.assign(**res, n=n_dest)
        out.loc[out.n.isna(), VALORES] = np.nan
        filas.append(out)
    return pd.concat(filas, ignore_index=True)


def _ha_hora(df: pd.DataFrame) -> pd.DataFrame:
    """E4: port a agregados del HA-principal del proyecto de tráfico (SARIMA y LightGBM, sus campeones a
    15–60 min, necesitan las series crudas del día y no aplican a un perfil típico; ver D-22)."""
    malla = _malla(df.route_id.unique()).to_frame(index=False)
    d = df.assign(hora=df.minuto // 60, **{f"_{c}": df[c] * df.n for c in VALORES})

    def media(claves):
        g = d.groupby(claves)[[f"_{c}" for c in VALORES] + ["n"]].sum()
        return g.assign(**{c: g[f"_{c}"] / g.n for c in VALORES})[[*VALORES, "n"]]

    por_hora = media(["route_id", "dow", "hora"])
    pool = media(["route_id", "minuto"])          # ruta × franja, todos los días
    ruta = media(["route_id"])
    out = malla.assign(hora=malla.minuto // 60)
    out = out.join(por_hora, on=["route_id", "dow", "hora"])
    for nivel, claves in ((pool, ["route_id", "minuto"]), (ruta, ["route_id"])):
        rel = out[claves].join(nivel, on=claves)
        falta = out.retraso_s.isna()
        out.loc[falta, [*VALORES, "n"]] = rel.loc[falta, [*VALORES, "n"]].to_numpy()
    return out.drop(columns="hora")


def _rellenar(df: pd.DataFrame) -> pd.DataFrame:
    """Llena la malla completa: (1) interpola huecos internos ≤ 60 min en el tiempo, (2) usa la media de
    los otros días en la misma franja, (3) toma la franja más cercana del mismo corredor y día."""
    df = df.set_index(["route_id", "dow", "minuto"]).reindex(_malla(df.route_id.unique())).reset_index()
    df["n"] = df["n"].fillna(0)
    por_serie = df.groupby(["route_id", "dow"])
    for col in VALORES:
        df[col] = por_serie[col].transform(
            lambda s: s.interpolate(limit=HUECO_INTERPOLABLE, limit_area="inside"))
    otros = df.groupby(["route_id", "minuto"])
    falta = df.retraso_s.isna()
    for col in VALORES:
        df.loc[falta, col] = otros[col].transform("mean")[falta]
    df.loc[falta, "n"] = otros["n"].transform("sum")[falta]
    df["n"] = df["n"].where(df["n"] > 0)      # interpoladas: heredan el n de la franja vecina con datos
    for col in [*VALORES, "n"]:
        df[col] = df.groupby(["route_id", "dow"])[col].transform(lambda s: s.ffill().bfill())
    return df


def _cerrar(df: pd.DataFrame) -> pd.DataFrame:
    """Recorta negativos, ordena p25 ≤ media ≤ p75 y redondea como el export."""
    df = df.copy()
    df[VALORES] = df[VALORES].clip(lower=0)
    df["p25_s"] = np.minimum(df.p25_s, df.retraso_s)
    df["p75_s"] = np.maximum(df.p75_s, df.retraso_s)
    # Primero a 6 decimales: quita el ruido de punto flotante que cambia entre plataformas (Linux del
    # contenedor vs. Mac/Windows) para que `dvc repro` dé el mismo archivo en todas las máquinas (F5).
    df[VALORES] = df[VALORES].round(6).round(1)
    df["n"] = df.n.round().astype(int)
    df["dow"] = df.dow.astype(int)
    df["minuto"] = df.minuto.astype(int)
    return df[COLUMNAS].sort_values(["route_id", "dow", "minuto"]).reset_index(drop=True)


ESTIMADORES = {"E0": "crudo", "E1": "suavizado", "E2": "agrupado", "E3": "armonicos", "E4": "ha_hora"}


def entrenar(perfil_agregado: pd.DataFrame, estimador: str = "agrupado", ventana_min: int = 20,
             grupos=GRUPOS_DEFECTO, k: int = 6) -> pd.DataFrame:
    """Estima el perfil típico. `estimador` acepta el id (E2) o el nombre (agrupado).

    - ventana_min: semiancho del suavizado (E1, E2), múltiplo de 10.
    - grupos: agrupación de días (E2, E3).
    - k: número de armónicos (E3).
    """
    nombre = ESTIMADORES.get(estimador, estimador)
    df = _limpiar(perfil_agregado)
    if nombre == "crudo":
        return _cerrar(df)
    if nombre == "suavizado":
        crudo = _suavizar(df, ventana_min, tuple((d,) for d in DIAS))
    elif nombre == "agrupado":
        crudo = _suavizar(df, ventana_min, grupos)
    elif nombre == "armonicos":
        crudo = _armonicos(df, k, grupos)
    elif nombre == "ha_hora":
        crudo = _ha_hora(df)
    else:
        raise ValueError(f"Estimador desconocido: {estimador}. Opciones: {ESTIMADORES}")
    return _cerrar(_rellenar(crudo))


def backtest(estimador: str = "E1", ventana_min: int = 10, k: int = 6) -> dict[str, float]:
    """Métricas fuera de muestra de UN estimador (F5): entrena con `perfil_entrenamiento.parquet`
    y evalúa contra `perfil_prueba_60min.parquet`, igual que `backtest_perfil.py` (F2) con el campeón.

    Devuelve MAE/RMSE/sesgo por franja horaria, cobertura del intervalo y el error del costo mensual
    de la empresa demo (%). Solo usa agregados (D-03).
    """
    import evaluacion_perfil as ev   # importa el dominio de la API: solo hace falta aquí

    ent, pru = ev.cargar_corte()
    modelo = entrenar(ent, estimador, ventana_min=ventana_min, k=k)
    dias = set(pru.dow.unique())
    demo = ev.empresa()
    horas, q = ev.costo(demo, modelo, dias=dias)
    horas_real, q_real = ev.costo(demo, ev.a_10min(pru), dias=dias)
    metricas = ev.metricas_celdas(modelo, pru)
    metricas.update({"error_costo_pct": abs(100 * (q - q_real) / q_real),
                     "error_horas_pct": abs(100 * (horas - horas_real) / horas_real)})
    return {m: round(float(v), 4) for m, v in metricas.items()}


def main() -> None:
    raiz = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--estimador", default="agrupado")
    ap.add_argument("--ventana-min", type=int, default=20)
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--entrada", type=Path, default=raiz / "data/agregados/perfil_retraso.parquet")
    ap.add_argument("--salida", type=Path, default=raiz / "data/agregados/pronostico_modelo.parquet")
    ap.add_argument("--copiar-seed", action="store_true",
                    help="también escribe services/api/seed/pronostico_modelo.parquet (D-15)")
    ap.add_argument("--backtest", action="store_true",
                    help="en vez de entrenar con todo el perfil, mide el estimador fuera de muestra y "
                         "escribe las métricas en --metricas (etapa `evaluar` de dvc.yaml, F5)")
    ap.add_argument("--metricas", type=Path, default=raiz / "metricas/backtest.json")
    ap.add_argument("--corte", default=None, help="fecha de corte entrenamiento/prueba (solo se registra)")
    a = ap.parse_args()
    if a.backtest:
        metricas = backtest(a.estimador, a.ventana_min, a.k)
        a.metricas.parent.mkdir(parents=True, exist_ok=True)
        salida = {"estimador": a.estimador, "ventana_min": a.ventana_min, "corte": a.corte, **metricas}
        a.metricas.write_text(json.dumps(salida, indent=2, ensure_ascii=False) + "\n")
        print(f"{a.metricas}: MAE {metricas['mae_s']:.1f} s, error del costo {metricas['error_costo_pct']:.2f} %")
        return
    modelo = entrenar(pd.read_parquet(a.entrada), a.estimador, ventana_min=a.ventana_min, k=a.k)
    modelo.to_parquet(a.salida, index=False)
    print(f"{a.salida}: {len(modelo)} filas ({a.estimador}, ventana ±{a.ventana_min} min)")
    if a.copiar_seed:
        seed = raiz / "services/api/seed/pronostico_modelo.parquet"
        modelo.to_parquet(seed, index=False)
        print(f"{seed}: copia para git (D-15)")


if __name__ == "__main__":
    main()
