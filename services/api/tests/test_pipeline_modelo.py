"""Pruebas de los pasos del DAG `reentreno_diario` (F5, scripts/pipeline_modelo.py)."""

import json
import shutil
import sys
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "scripts"))

import pipeline_modelo as pm  # noqa: E402


@pytest.fixture
def repo(tmp_path):
    """Un repo mínimo: params.yaml, la copia del perfil en seed/ y data/agregados/ vacío."""
    shutil.copyfile(RAIZ / "params.yaml", tmp_path / "params.yaml")
    seed = tmp_path / "services/api/seed"
    seed.mkdir(parents=True)
    shutil.copyfile(RAIZ / "services/api/seed/perfil_retraso.parquet", seed / "perfil_retraso.parquet")
    (tmp_path / "data/agregados").mkdir(parents=True)
    return tmp_path


REGLA = {"empate_costo_pp": 1, "max_empeora_mae_pct": 5}


def test_decidir_por_error_del_costo_y_mae_en_empate():
    actual = {"error_costo_pct": 2.0, "mae_s": 200.0}

    def nuevo(costo, mae):
        return {"disponible": True, "error_costo_pct": costo, "mae_s": mae}

    assert pm.decidir(nuevo(0.5, 400.0), actual, REGLA)[0]          # mejora > 1 pp: el MAE no importa
    assert not pm.decidir(nuevo(3.5, 100.0), actual, REGLA)[0]      # empeora > 1 pp: el MAE no lo salva
    assert pm.decidir(nuevo(2.8, 210.0), actual, REGLA)[0]          # empate y MAE +5 % justo: se publica
    assert not pm.decidir(nuevo(1.5, 211.0), actual, REGLA)[0]      # empate y MAE +5.5 %: se conserva
    assert pm.decidir(nuevo(9.9, 999.0), None, REGLA)[0]            # nada publicado aún
    assert not pm.decidir({"disponible": False}, actual, REGLA)[0]  # sin evidencia, no


def test_sin_dvc_ni_corte_usa_seed_entrena_y_no_publica(repo, monkeypatch):
    monkeypatch.setattr(pm.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("sin dvc")))
    corrida = repo / "corrida"
    origen = pm.obtener(corrida, repo)
    assert origen["fuente"] == "seed" and not origen["corte_disponible"]
    assert (repo / "data/agregados/perfil_retraso.parquet").exists()

    assert pm.backtest(corrida, repo) == {"disponible": False,
                                          "motivo": "faltan los agregados de entrenamiento/prueba"}
    info = pm.entrenar(corrida, repo)
    assert info["estimador"] == "E1" and info["filas"] > 0
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    assert pm.registrar(corrida, repo)["run_id"] is None

    res = pm.publicar(corrida, repo)
    assert not res["publicado"]
    assert not (repo / "data/agregados/pronostico_modelo.parquet").exists()


def test_publica_y_actualiza_metricas(repo):
    corrida = repo / "corrida"
    shutil.copyfile(repo / "services/api/seed/perfil_retraso.parquet", repo / "data/agregados/perfil_retraso.parquet")
    pm.entrenar(corrida, repo)
    (corrida / "backtest.json").write_text(json.dumps({"disponible": True, "error_costo_pct": 0.5, "mae_s": 205.0}))
    (repo / "metricas").mkdir()
    (repo / "metricas/backtest.json").write_text(json.dumps({"error_costo_pct": 0.2, "mae_s": 200.0}))

    assert pm.publicar(corrida, repo)["publicado"]
    publicado = pd.read_parquet(repo / "data/agregados/pronostico_modelo.parquet")
    pd.testing.assert_frame_equal(publicado, pd.read_parquet(corrida / "pronostico_modelo.parquet"))
    assert json.loads((repo / "metricas/backtest.json").read_text())["mae_s"] == 205.0
    assert not list((repo / "data/agregados").glob(".*.tmp"))                    # copia atómica

    (corrida / "backtest.json").write_text(json.dumps({"disponible": True, "error_costo_pct": 2.0, "mae_s": 150.0}))
    assert not pm.publicar(corrida, repo)["publicado"]                             # +1.5 pp en el costo: se conserva
    assert json.loads((repo / "metricas/backtest.json").read_text())["mae_s"] == 205.0
