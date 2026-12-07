"""Corre el set de evaluación del agente con varios LLMs y registra en MLflow (F4, tarea 6).

Métricas por modelo: exactitud de cifras (las de `evaluacion/preguntas.json` presentes en la
respuesta), % de respuestas verificadas por el validador, herramienta correcta (las usadas
cubren las esperadas), latencia p50/p95 y costo por consulta. Experimento `agente` en MLflow
(solo si `MLFLOW_TRACKING_URI` está definida, como en los demás scripts). Cada quien corre
con **su propia llave** de OpenRouter: se lee de `OPENROUTER_API_KEY` o, en desarrollo, del
`.env` de la raíz (nunca se imprime ni se registra).

    cd services/api
    MLFLOW_TRACKING_URI=http://localhost:5000 uv run --with mlflow-skinny==2.22.* python ../../scripts/evaluar_agente.py

Opciones útiles: `--limite 3` (corrida rápida), `--modelos id1,id2`, `--max-costo-usd`
(presupuesto; el set completo × 4 modelos debería quedar muy por debajo de $2, se mide).

Candidatos de F4 verificados el 7-dic-2026 en OpenRouter (disponibles y con soporte de
herramientas): deepseek/deepseek-v4-flash, qwen/qwen3.8-flash, openai/gpt-6-luna,
anthropic/claude-haiku-5.5 y mistralai/mistral-small-2603.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "services" / "api"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("CONFIG_DIR", str(RAIZ / "config"))
os.environ.setdefault("DATA_DIR", str(RAIZ / "data"))

from generar_evaluacion_agente import asegurar_empresa_demo  # noqa: E402

from app import esquemas as E  # noqa: E402
from app.agente import agente  # noqa: E402
from app.agente.validador import extraer_cifras  # noqa: E402
from app.db import SessionLocal, migrar  # noqa: E402

EXPERIMENTO = "agente"
MODELOS_DEFECTO = [
    "deepseek/deepseek-v4-flash",    # barato
    "qwen/qwen3.8-flash",            # barato-medio
    "openai/gpt-6-luna",             # medio
    "anthropic/claude-haiku-5.5",    # fuerte
]
SALIDA = RAIZ / "evaluacion" / "resultados.json"


def _llave() -> str:
    if os.getenv("OPENROUTER_API_KEY"):
        return os.environ["OPENROUTER_API_KEY"]
    ruta = RAIZ / ".env"
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            if linea.startswith("OPENROUTER_API_KEY="):
                return linea.split("=", 1)[1].strip()
    return ""


def _exactitud(respuesta: str, esperadas: list[dict]) -> bool:
    """True si toda cifra esperada aparece en la respuesta (con la tolerancia del validador)."""
    extraidas = extraer_cifras(respuesta)
    for esperada in esperadas:
        valor = float(esperada["valor"])
        presentes = [abs(c.valor - valor) <= c.tolerancia for c in extraidas]
        # porcentajes como fracción en la herramienta (0.42) también valen como 42 %
        if not any(presentes) and abs(valor) < 1.5:
            presentes = [abs(c.valor - 100 * valor) <= c.tolerancia for c in extraidas]
        if not any(presentes):
            return False
    return True


def _percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = min(len(ordenados) - 1, int(round(p / 100 * (len(ordenados) - 1))))
    return ordenados[indice]


def _una_pregunta(tarea: tuple) -> tuple[str, dict]:
    """Una conversación agente-pregunta en su propio proceso (sesión de BD propia)."""
    modelo, pregunta, empresa_id, llave = tarea
    t0 = time.perf_counter()
    try:
        with SessionLocal() as db:
            salida = agente.responder(
                db, E.ChatIn(empresa_id=empresa_id, mensaje=pregunta["pregunta"]),
                modelo=modelo, api_key=llave)
        error = None
    except Exception as err:      # un modelo caído no detiene a los demás
        salida, error = None, f"{type(err).__name__}: {err}"
    latencia = (time.perf_counter() - t0) * 1000
    esperadas = pregunta.get("herramientas_esperadas", [])
    return modelo, {
        "id": pregunta["id"], "categoria": pregunta["categoria"],
        "error": error,
        "verificada": bool(salida and salida.verificada),
        "exactitud": bool(salida and _exactitud(salida.respuesta, pregunta.get("cifras_esperadas", []))),
        "herramienta_ok": bool(salida and set(esperadas) <= set(salida.herramientas_usadas)),
        "herramientas_usadas": list(salida.herramientas_usadas) if salida else [],
        "latencia_ms": round(latencia, 1),
        "costo_usd": salida.costo_usd if salida else None,
        "respuesta": salida.respuesta if salida else "",
    }


def correr(modelos: list[str], limite: int | None, max_costo: float, llave: str,
           trabajadores: int = 3) -> dict:
    documento = json.loads((RAIZ / "evaluacion" / "preguntas.json").read_text(encoding="utf-8"))
    preguntas = documento["preguntas"][:limite] if limite else documento["preguntas"]
    migrar()
    with SessionLocal() as db:
        empresa_id = asegurar_empresa_demo(db).id
    tareas = [(m, p, empresa_id, llave) for m in modelos for p in preguntas]
    por_modelo: dict[str, dict[str, dict]] = {m: {} for m in modelos}
    gasto = 0.0
    if trabajadores > 1:
        import multiprocessing as mp
        from concurrent.futures import ProcessPoolExecutor, as_completed

        ctx = mp.get_context("spawn")
        with ProcessPoolExecutor(max_workers=trabajadores, mp_context=ctx) as ex:
            futuros = {ex.submit(_una_pregunta, t): t for t in tareas}
            for futuro in as_completed(futuros):
                if gasto > max_costo:
                    for f in futuros:
                        f.cancel()
                    print(f"Presupuesto ${max_costo} alcanzado; se detiene la corrida.", flush=True)
                    break
                modelo, fila = futuro.result()
                por_modelo[modelo][fila["id"]] = fila
                if fila["costo_usd"]:
                    gasto += fila["costo_usd"]
                print(f"[{modelo}] {fila['id']}: verificada={fila['verificada']} "
                      f"exactitud={fila['exactitud']} error={fila['error'] or '-'}", flush=True)
    else:
        for tarea in tareas:
            if gasto > max_costo:
                print(f"Presupuesto ${max_costo} alcanzado; se detiene la corrida.")
                break
            modelo, fila = _una_pregunta(tarea)
            por_modelo[modelo][fila["id"]] = fila
            if fila["costo_usd"]:
                gasto += fila["costo_usd"]
            print(f"[{modelo}] {fila['id']}: verificada={fila['verificada']} "
                  f"exactitud={fila['exactitud']} error={fila['error'] or '-'}", flush=True)
    resultados: dict = {"meta": {"n_preguntas": len(preguntas), "fecha": time.strftime("%Y-%m-%d"),
                                 "empresa_demo": documento["meta"]["empresa_demo"]},
                        "modelos": {}}
    for modelo in modelos:
        filas = [por_modelo[modelo][p["id"]] for p in preguntas if p["id"] in por_modelo[modelo]]
        latencias = [f["latencia_ms"] for f in filas]
        n = len(filas) or 1
        costo_modelo = sum(f["costo_usd"] or 0 for f in filas)
        resultados["modelos"][modelo] = {
            "n": len(filas),
            "exactitud_cifras": round(sum(f["exactitud"] for f in filas) / n, 4),
            "pct_verificadas": round(sum(f["verificada"] for f in filas) / n, 4),
            "herramienta_correcta": round(sum(f["herramienta_ok"] for f in filas) / n, 4),
            "latencia_p50_ms": round(_percentil(latencias, 50), 1),
            "latencia_p95_ms": round(_percentil(latencias, 95), 1),
            "costo_total_usd": round(costo_modelo, 6),
            "costo_por_consulta_usd": round(costo_modelo / n, 6),
            "errores": sum(1 for f in filas if f["error"]),
            "detalle": filas,
        }
    resultados["meta"]["costo_total_corrida_usd"] = round(gasto, 6)
    return resultados


def registrar(resultados: dict) -> None:
    import mlflow

    try:
        import langchain  # noqa: F401  # tracing de LangChain solo si el entorno lo tiene
        mlflow.langchain.autolog()
    except Exception:
        print("langchain no instalado: sin autolog (el agente usa httpx directo, ver D-27).")
    mlflow.set_experiment(EXPERIMENTO)
    for modelo, r in resultados["modelos"].items():
        with mlflow.start_run(run_name=modelo) as run:
            mlflow.log_params({"modelo": modelo, "n_preguntas": r["n"],
                               "empresa": f"{resultados['meta']['empresa_demo']['nombre']}, "
                                          f"n={resultados['meta']['empresa_demo']['n_trabajadores']}"})
            mlflow.log_metrics({k: float(v) for k, v in r.items()
                                if isinstance(v, (int, float)) and k != "n"})
            mlflow.set_tag("run_id", run.info.run_id)
            resultados["modelos"][modelo]["run_id"] = run.info.run_id


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--modelos", default=",".join(MODELOS_DEFECTO))
    ap.add_argument("--limite", type=int, default=None, help="solo las primeras N preguntas")
    ap.add_argument("--max-costo-usd", type=float, default=2.0)
    ap.add_argument("--trabajadores", type=int, default=3,
                    help="conversaciones en paralelo (procesos); 1 = secuencial en este proceso")
    args = ap.parse_args()
    llave = _llave()
    if not llave:
        raise SystemExit("Falta OPENROUTER_API_KEY (propia, ver .env.example); no se corre la evaluación.")
    modelos = [m.strip() for m in args.modelos.split(",") if m.strip()]
    resultados = correr(modelos, args.limite, args.max_costo_usd, llave,
                       trabajadores=args.trabajadores)
    if os.getenv("MLFLOW_TRACKING_URI"):
        registrar(resultados)
    else:
        print("MLFLOW_TRACKING_URI vacío: no se registró en MLflow.")
    SALIDA.write_text(json.dumps(resultados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n{'modelo':38} {'exact.':>7} {'verif.':>7} {'herr.':>6} {'p50 ms':>8} {'p95 ms':>8} {'$/consulta':>12}")
    for modelo, r in resultados["modelos"].items():
        print(f"{modelo:38} {r['exactitud_cifras']:7.2f} {r['pct_verificadas']:7.2f} "
              f"{r['herramienta_correcta']:6.2f} {r['latencia_p50_ms']:8.0f} {r['latencia_p95_ms']:8.0f} "
              f"{r['costo_por_consulta_usd']:12.6f}")
    print(f"Costo total de la corrida: ${resultados['meta']['costo_total_corrida_usd']:.6f} "
          f"→ {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
