"""Pruebas de los estimadores de F2 (scripts/modelos_perfil.py) sobre la copia del perfil en seed/."""

import sys
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "scripts"))

from modelos_perfil import COLUMNAS, MINUTOS, entrenar  # noqa: E402

PERFIL = pd.read_parquet(RAIZ / "services/api/seed/perfil_retraso.parquet")


@pytest.mark.parametrize("estimador", ["E1", "E2", "E3", "E4"])
def test_sin_huecos_ni_negativos(estimador):
    m = entrenar(PERFIL, estimador)
    assert list(m.columns) == COLUMNAS
    rutas = PERFIL.route_id.nunique()
    assert len(m) == rutas * 5 * len(MINUTOS)                     # lun–vie, 05:00–20:50, sin huecos
    assert not m[["retraso_s", "p25_s", "p75_s"]].isna().any().any()
    assert (m[["retraso_s", "p25_s", "p75_s"]] >= 0).all().all()
    assert ((m.p25_s <= m.retraso_s) & (m.retraso_s <= m.p75_s)).all()
    assert (m.n >= 1).all()


def test_llena_un_dia_sin_datos():
    sin_martes = PERFIL[PERFIL.dow != 1]
    m = entrenar(sin_martes, "agrupado")
    martes = m[m.dow == 1]
    assert len(martes) == PERFIL.route_id.nunique() * len(MINUTOS)
    assert martes.retraso_s.gt(0).mean() > 0.9


def test_crudo_es_la_linea_base():
    m = entrenar(PERFIL, "E0")
    assert len(m) == len(PERFIL)
    base = PERFIL.sort_values(["route_id", "dow", "minuto"]).reset_index(drop=True)
    assert (m.retraso_s - base.retraso_s.clip(lower=0)).abs().max() < 0.06


def test_suavizado_reduce_saltos():
    crudo, suave = entrenar(PERFIL, "E0"), entrenar(PERFIL, "E1")

    def salto(df):
        return df.sort_values(["route_id", "dow", "minuto"]).groupby(["route_id", "dow"]).retraso_s.diff().abs().median()

    assert salto(suave) < salto(crudo)


def test_estimador_desconocido():
    with pytest.raises(ValueError):
        entrenar(PERFIL, "E9")


def test_pronostico_usando_otro_perfil():
    from app.dominio import pronostico

    m = entrenar(PERFIL, "agrupado")
    with pronostico.usando(m, "prueba"):
        assert pronostico.fuente() == "prueba"
        r = pronostico.retraso("c1_roosevelt_entrada", 1, 7 * 60 + 5)
        assert r is not None and r[1] <= r[0] <= r[2]
    assert pronostico.fuente() != "prueba"


def test_campeon_entregado_en_seed():
    """El parquet que usa la API (seed/, D-15) cumple el contrato de F2 y es el campeón de D-22."""
    seed = pd.read_parquet(RAIZ / "services/api/seed/pronostico_modelo.parquet")
    assert list(seed.columns) == COLUMNAS
    assert len(seed) == PERFIL.route_id.nunique() * 5 * len(MINUTOS)
    assert not seed[["retraso_s", "p25_s", "p75_s"]].isna().any().any()
    assert (seed[["retraso_s", "p25_s", "p75_s"]] >= 0).all().all()
    assert ((seed.p25_s <= seed.retraso_s) & (seed.retraso_s <= seed.p75_s)).all()
    assert (seed.n >= 3).all()                                                    # D-03
    pd.testing.assert_frame_equal(seed, entrenar(PERFIL, "E1", ventana_min=10), check_dtype=False)


CORTE = RAIZ / "data/agregados/perfil_entrenamiento.parquet"


@pytest.mark.skipif(not CORTE.exists(), reason="sin perfil_entrenamiento.parquet (dvc pull)")
def test_backtest_del_campeon():
    """Etapa `evaluar` de dvc.yaml (F5): el campeón E1 ±10 min reproduce las cifras de F2 (D-22)."""
    from modelos_perfil import backtest

    m = backtest("E1", 10)
    assert {"mae_s", "rmse_s", "sesgo_s", "cobertura_intervalo", "error_costo_pct"} <= set(m)
    assert m["celdas_con_prediccion"] == 1.0
    assert 150 < m["mae_s"] < 260
    assert m["error_costo_pct"] < 5


def test_pipeline_dvc_usa_el_campeon():
    import yaml

    params = yaml.safe_load((RAIZ / "params.yaml").read_text())
    etapas = yaml.safe_load((RAIZ / "dvc.yaml").read_text())["stages"]
    assert params["modelo"]["estimador"] == "E1" and params["modelo"]["ventana_min"] == 10   # D-22
    assert set(etapas) == {"evaluar", "entrenar", "copiar_seed"}
    assert "data/agregados/pronostico_modelo.parquet" in etapas["entrenar"]["outs"]
