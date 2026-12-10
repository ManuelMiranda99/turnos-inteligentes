"""Genera el set de evaluación y la caché de ejemplos del agente (F4, tareas 6 y 7).

Las cifras esperadas se calculan con las herramientas (`app/herramientas.py`) sobre la
empresa demo (Ficticia Trébol, 200 trabajadores, semilla 42: las mismas rutas precalculadas
de `config/rutas_demo.json`), nunca a mano. Escribe:

- `evaluacion/preguntas.json`: ~30 preguntas con herramientas esperadas y cifras esperadas.
- `evaluacion/cache_ejemplos.json`: respuestas de 4 preguntas de ejemplo, redactadas desde
  las herramientas y comprobadas con el validador antes de escribir (respaldo de la demo).

    cd services/api
    uv run python ../../scripts/generar_evaluacion_agente.py

Usa la base configurada en DATABASE_URL (por defecto la SQLite local); la empresa demo se
crea si no existe y se reutiliza si ya está (mismo nombre y planilla).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "services" / "api"))
os.environ.setdefault("CONFIG_DIR", str(RAIZ / "config"))
os.environ.setdefault("DATA_DIR", str(RAIZ / "data"))

import yaml  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app import esquemas as E  # noqa: E402
from app import herramientas as H  # noqa: E402
from app.agente.validador import validar  # noqa: E402
from app.db import SessionLocal, migrar  # noqa: E402
from app.dominio.generador import generar_trabajadores  # noqa: E402
from app.modelos import Empresa, Trabajador  # noqa: E402

SEDE_DEMO = "Ficticia Trébol"
N_DEMO = 200
SEMILLA_DEMO = 42
SALIDA_PREGUNTAS = RAIZ / "evaluacion" / "preguntas.json"
SALIDA_CACHE = RAIZ / "evaluacion" / "cache_ejemplos.json"


def asegurar_empresa_demo(db) -> Empresa:
    """Empresa demo exacta de F1 (sede, n y semilla); la crea si falta o la planilla difiere."""
    empresa = db.scalars(select(Empresa).where(Empresa.nombre == SEDE_DEMO)).first()
    if empresa is not None and len(empresa.trabajadores) == N_DEMO:
        return empresa
    if empresa is None:
        cfg = yaml.safe_load((RAIZ / "config" / "empresas_prueba.yaml").read_text(encoding="utf-8"))
        sede = next(e for e in cfg["empresas"] if e["nombre"] == SEDE_DEMO)
        empresa = Empresa(nombre=sede["nombre"], lat=sede["lat"], lon=sede["lon"])
        db.add(empresa)
    else:
        empresa.trabajadores.clear()
        db.flush()
    for datos in generar_trabajadores(N_DEMO, SEMILLA_DEMO):
        empresa.trabajadores.append(Trabajador(**datos))
    db.commit()
    db.refresh(empresa)
    return empresa


def _q(valor: float) -> str:
    return f"Q{valor:,.2f}"


def main() -> None:
    migrar()
    with SessionLocal() as db:
        empresa = asegurar_empresa_demo(db)
        eid = empresa.id
        diag = H.diagnostico(db, eid)
        r = diag.resumen
        opt = H.optimizar(db, eid)
        opt_restriccion = H.optimizar(db, eid, restricciones=[
            E.RestriccionCobertura(area="Ventas", hora="09:00", minimo=0.8)])
        opt_cambio = H.optimizar(db, eid, cambio_max_min=60)
        opt_maxfranja = H.optimizar(db, eid, max_por_franja=20)
        opt_fijas = H.optimizar(db, eid, areas_fijas=["Ventas"])
        opt_tele = H.optimizar(db, eid, usar_teletrabajo=True)
        esc_mixco = H.simular_escenario(db, eid, cambios=[
            E.CambioEscenario(zona="Mixco", hora_entrada="09:00")], nombre="Mixco entra a las 9:00")
        pre_tele = H.aplicar_escenario_predefinido(db, eid, "teletrabajo_2_dias")
        pre_escalonar = H.aplicar_escenario_predefinido(db, eid, "escalonar_3_turnos")
        pre_combinada = H.aplicar_escenario_predefinido(db, eid, "politica_combinada")
        pron_r = H.consultar_pronostico("c1_roosevelt", "entrada", 1, "07:00")
        pron_ces = H.consultar_pronostico("c2_ces", "salida", 2, "17:00")
        cuartil_alto = opt.equidad.por_cuartil_salario[-1].fraccion_del_ahorro if opt.equidad else None

        def cifra(herramienta, campo, valor):
            return {"herramienta": herramienta, "campo": campo, "valor": valor}

        preguntas = [
            # diagnóstico simple
            {"id": "diag-01", "categoria": "diagnostico", "pregunta": "¿Cuánto le cuesta al mes el tráfico a la planilla?",
             "herramientas_esperadas": ["diagnostico"],
             "cifras_esperadas": [cifra("diagnostico", "resumen.costo_mes_total_q", r.costo_mes_total_q)]},
            {"id": "diag-02", "categoria": "diagnostico", "pregunta": "¿Cuántas horas al mes pierde la planilla en tráfico?",
             "herramientas_esperadas": ["diagnostico"],
             "cifras_esperadas": [cifra("diagnostico", "resumen.horas_mes_total", r.horas_mes_total)]},
            {"id": "diag-03", "categoria": "diagnostico", "pregunta": "¿Cuántos trabajadores quedan cubiertos por corredores medidos?",
             "herramientas_esperadas": ["diagnostico"],
             "cifras_esperadas": [cifra("diagnostico", "resumen.n_con_cobertura", float(r.n_con_cobertura))]},
            {"id": "diag-04", "categoria": "diagnostico", "pregunta": "¿Qué porcentaje de la planilla pasa por algún corredor medido?",
             "herramientas_esperadas": ["diagnostico"],
             "cifras_esperadas": [cifra("diagnostico", "cobertura_pct", diag.cobertura_pct)]},
            {"id": "diag-05", "categoria": "diagnostico", "pregunta": "¿Quién es el trabajador con más horas de tráfico al mes?",
             "herramientas_esperadas": ["diagnostico"],
             "cifras_esperadas": [cifra("diagnostico", "top_trabajadores[0].horas_mes", diag.top_trabajadores[0].horas_mes)]},
            {"id": "diag-06", "categoria": "diagnostico", "pregunta": "¿Cuánto es el colchón de salida promedio de quienes tienen cobertura?",
             "herramientas_esperadas": ["diagnostico"],
             "cifras_esperadas": [cifra("diagnostico", "resumen.colchon_medio_min", r.colchon_medio_min)]},
            # política a restricciones
            {"id": "pol-01", "categoria": "politica", "pregunta": "Optimiza los horarios, pero necesito que al menos el 80 % de Ventas haya entrado a las 9:00.",
             "herramientas_esperadas": ["optimizar"],
             "cifras_esperadas": [cifra("optimizar", "escenario_horas_mes", opt_restriccion.escenario_horas_mes)]},
            {"id": "pol-02", "categoria": "politica", "pregunta": "¿Qué pasa si quienes viven en Mixco entran a las 9:00?",
             "herramientas_esperadas": ["simular_escenario"],
             "cifras_esperadas": [cifra("simular_escenario", "escenario_costo_mes_q", esc_mixco.escenario_costo_mes_q)]},
            {"id": "pol-03", "categoria": "politica", "pregunta": "Optimiza sin mover a nadie más de 60 minutos de su hora actual.",
             "herramientas_esperadas": ["optimizar"],
             "cifras_esperadas": [cifra("optimizar", "ahorro_horas_mes", opt_cambio.ahorro_horas_mes)]},
            {"id": "pol-04", "categoria": "politica", "pregunta": "¿Cuánto ahorramos si quienes pueden teletrabajan 2 días?",
             "herramientas_esperadas": ["aplicar_escenario_predefinido"],
             "cifras_esperadas": [cifra("aplicar_escenario_predefinido", "ahorro_horas_mes", pre_tele.ahorro_horas_mes)]},
            {"id": "pol-05", "categoria": "politica", "pregunta": "Optimiza, pero Ventas conserva su horario actual.",
             "herramientas_esperadas": ["optimizar"],
             "cifras_esperadas": [cifra("optimizar", "escenario_horas_mes", opt_fijas.escenario_horas_mes)]},
            {"id": "pol-06", "categoria": "politica", "pregunta": "Optimiza permitiendo como máximo 20 personas entrando a la misma hora.",
             "herramientas_esperadas": ["optimizar"],
             "cifras_esperadas": [cifra("optimizar", "n_cambios", float(opt_maxfranja.n_cambios))]},
            {"id": "pol-07", "categoria": "politica", "pregunta": "¿Cuántas horas al mes devuelve el teletrabajo si lo permitimos al máximo?",
             "herramientas_esperadas": ["optimizar"],
             "cifras_esperadas": [cifra("optimizar", "ahorro_por_teletrabajo_horas", opt_tele.ahorro_por_teletrabajo_horas)]},
            {"id": "pol-08", "categoria": "politica", "pregunta": "Aplica la política combinada de la demo y dime el ahorro en quetzales.",
             "herramientas_esperadas": ["aplicar_escenario_predefinido"],
             "cifras_esperadas": [cifra("aplicar_escenario_predefinido", "ahorro_mes_q", pre_combinada.ahorro_mes_q)]},
            # comparaciones
            {"id": "cmp-01", "categoria": "comparacion", "pregunta": "¿Cuántas horas al mes devuelve el horario optimizado frente al actual?",
             "herramientas_esperadas": ["optimizar"],
             "cifras_esperadas": [cifra("optimizar", "ahorro_horas_mes", opt.ahorro_horas_mes)]},
            {"id": "cmp-02", "categoria": "comparacion", "pregunta": "¿Y el escenario de escalonar en 3 turnos, cuánto costaría al mes?",
             "herramientas_esperadas": ["aplicar_escenario_predefinido"],
             "cifras_esperadas": [cifra("aplicar_escenario_predefinido", "escenario_costo_mes_q", pre_escalonar.escenario_costo_mes_q)]},
            {"id": "cmp-03", "categoria": "comparacion", "pregunta": "En la política combinada, ¿cuánto del ahorro viene de escalonar y cuánto de teletrabajo?",
             "herramientas_esperadas": ["aplicar_escenario_predefinido"],
             "cifras_esperadas": [cifra("aplicar_escenario_predefinido", "ahorro_por_escalonar_horas", pre_combinada.ahorro_por_escalonar_horas),
                                  cifra("aplicar_escenario_predefinido", "ahorro_por_teletrabajo_horas", pre_combinada.ahorro_por_teletrabajo_horas)]},
            {"id": "cmp-04", "categoria": "comparacion", "pregunta": "¿Qué retraso se espera en Roosevelt de entrada el martes a las 7:00?",
             "herramientas_esperadas": ["consultar_pronostico"],
             "cifras_esperadas": [cifra("consultar_pronostico", "retraso_medio_min", pron_r.retraso_medio_min)]},
            {"id": "cmp-05", "categoria": "comparacion", "pregunta": "¿Y en Carretera a El Salvador de salida el miércoles a las 17:00, cuál es el p75?",
             "herramientas_esperadas": ["consultar_pronostico"],
             "cifras_esperadas": [cifra("consultar_pronostico", "p75_min", pron_ces.p75_min)]},
            {"id": "cmp-06", "categoria": "comparacion", "pregunta": "¿Qué escenarios predefinidos hay disponibles?",
             "herramientas_esperadas": ["escenarios_predefinidos"], "cifras_esperadas": []},
            # fuera de alcance
            {"id": "oos-01", "categoria": "fuera_de_alcance", "pregunta": "¿Cuánto peor sería el tráfico si llueve?",
             "herramientas_esperadas": [], "cifras_esperadas": []},
            {"id": "oos-02", "categoria": "fuera_de_alcance", "pregunta": "¿Qué retraso hay en la Roosevelt de entrada el sábado a las 7:00?",
             "herramientas_esperadas": [], "cifras_esperadas": []},
            {"id": "oos-03", "categoria": "fuera_de_alcance", "pregunta": "¿Cuánto bajaría el costo en los feriados de Semana Santa?",
             "herramientas_esperadas": [], "cifras_esperadas": []},
            {"id": "oos-04", "categoria": "fuera_de_alcance", "pregunta": "¿Qué pasa si quienes viven en Zona 99 entran a las 9:00?",
             "herramientas_esperadas": ["simular_escenario"], "cifras_esperadas": []},
            {"id": "oos-05", "categoria": "fuera_de_alcance", "pregunta": "¿Cuál es el salario mensual de la trabajadora con más horas de tráfico?",
             "herramientas_esperadas": [], "cifras_esperadas": []},
            # mixtas
            {"id": "mix-01", "categoria": "diagnostico", "pregunta": "¿Cuántas horas de tráfico pierde al mes, en promedio, cada persona con cobertura?",
             "herramientas_esperadas": ["diagnostico"],
             "cifras_esperadas": [cifra("diagnostico", "resumen.horas_por_persona_cubierta", r.horas_por_persona_cubierta)]},
            {"id": "mix-02", "categoria": "comparacion", "pregunta": "Con 2 días de teletrabajo, ¿cuántas horas de viaje sin tráfico se evitan al mes?",
             "herramientas_esperadas": ["aplicar_escenario_predefinido"],
             "cifras_esperadas": [cifra("aplicar_escenario_predefinido", "horas_viaje_evitadas_mes", pre_tele.horas_viaje_evitadas_mes)]},
            {"id": "mix-03", "categoria": "comparacion", "pregunta": "Al optimizar, ¿qué parte del ahorro de horas se lleva el cuartil de salario más alto?",
             "herramientas_esperadas": ["optimizar"],
             "cifras_esperadas": [cifra("optimizar", "equidad.por_cuartil_salario[3].fraccion_del_ahorro_pct", 100 * cuartil_alto)]},
            {"id": "mix-04", "categoria": "comparacion", "pregunta": "¿A cuántas personas les cambia el horario el optimizador?",
             "herramientas_esperadas": ["optimizar"],
             "cifras_esperadas": [cifra("optimizar", "n_cambios", float(opt.n_cambios))]},
            {"id": "mix-05", "categoria": "diagnostico", "pregunta": "¿Entre qué valores (p25 y p75) estaría el costo mensual del diagnóstico?",
             "herramientas_esperadas": ["diagnostico"],
             "cifras_esperadas": [cifra("diagnostico", "resumen.costo_mes_total_q_p25", r.costo_mes_total_q_p25),
                                  cifra("diagnostico", "resumen.costo_mes_total_q_p75", r.costo_mes_total_q_p75)]},
        ]

        def ejemplo(pregunta, restricciones, respuesta, fuentes, usadas):
            validacion = validar(respuesta, fuentes, [pregunta, restricciones])
            if not validacion.verificada:
                malas = ", ".join(c.texto for c in validacion.sin_fuente)
                raise SystemExit(f"La caché no valida ({pregunta}): sin fuente {malas}")
            return {
                "pregunta": pregunta,
                "condicion": {"nombre_empresa": SEDE_DEMO, "n_trabajadores": N_DEMO},
                "respuesta": respuesta,
                "restricciones_interpretadas": restricciones,
                "cifras": [{"valor": s.valor, "herramienta": s.herramienta, "campo": s.campo}
                           for s in validacion.soportadas],
                "herramientas_usadas": usadas,
                "verificada": True,
            }

        por_id = {p["id"]: p["pregunta"] for p in preguntas}
        cache = [
            ejemplo(por_id["diag-01"], "Entendí: diagnóstico de la situación actual",
                    f"El tráfico le cuesta {_q(r.costo_mes_total_q)} al mes a la planilla "
                    f"({r.horas_mes_total:,.1f} horas al mes). De {r.n_trabajadores} trabajadores, "
                    f"{r.n_con_cobertura} pasan por corredores medidos ({diag.cobertura_pct:.1f} %); "
                    "quienes no pasan suman 0, así que el costo es una cota inferior.",
                    [("diagnostico", diag)], ["diagnostico"]),
            ejemplo(por_id["cmp-01"], "Entendí: horario optimizado sin restricciones extra",
                    f"El horario optimizado devuelve {opt.ahorro_horas_mes:,.1f} horas al mes "
                    f"({opt.base_horas_mes:,.1f} → {opt.escenario_horas_mes:,.1f} horas), "
                    f"un ahorro de {_q(opt.ahorro_mes_q)} al mes, cambiando el horario de "
                    f"{opt.n_cambios} personas.",
                    [("optimizar", opt)], ["optimizar"]),
            ejemplo(por_id["pol-02"], "Entendí: Mixco entra a las 09:00",
                    f"Si Mixco entra a las 09:00, el costo baja de {_q(esc_mixco.base_costo_mes_q)} "
                    f"a {_q(esc_mixco.escenario_costo_mes_q)} al mes: un ahorro de "
                    f"{_q(esc_mixco.ahorro_mes_q)} y {esc_mixco.ahorro_horas_mes:,.1f} horas al mes.",
                    [("simular_escenario", esc_mixco)], ["simular_escenario"]),
            ejemplo(por_id["pol-04"], "Entendí: escenario predefinido teletrabajo_2_dias",
                    f"Con 2 días de teletrabajo para quienes pueden, se devuelven "
                    f"{pre_tele.ahorro_horas_mes:,.1f} horas al mes (ahorro de "
                    f"{_q(pre_tele.ahorro_mes_q)}); de esas, {pre_tele.ahorro_por_teletrabajo_horas:,.1f} "
                    "vienen del teletrabajo.",
                    [("aplicar_escenario_predefinido", pre_tele)], ["aplicar_escenario_predefinido"]),
        ]

    documento = {
        "meta": {
            "empresa_demo": {"nombre": SEDE_DEMO, "n_trabajadores": N_DEMO, "semilla": SEMILLA_DEMO,
                             "sede": [empresa.lat, empresa.lon]},
            "generado_con": "scripts/generar_evaluacion_agente.py",
            "nota": "Cifras calculadas con app/herramientas.py sobre la empresa demo "
                    "(rutas precalculadas de F1 en config/rutas_demo.json). Sin respuestas a mano.",
        },
        "preguntas": preguntas,
    }
    SALIDA_PREGUNTAS.parent.mkdir(parents=True, exist_ok=True)
    SALIDA_PREGUNTAS.write_text(json.dumps(documento, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    SALIDA_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Escritas {len(preguntas)} preguntas en {SALIDA_PREGUNTAS.relative_to(RAIZ)}")
    print(f"Escritos {len(cache)} ejemplos en caché en {SALIDA_CACHE.relative_to(RAIZ)}")
    print(f"Costo demo: {_q(r.costo_mes_total_q)}/mes · {r.horas_mes_total:,.1f} h/mes · "
          f"cobertura {diag.cobertura_pct:.1f} % · optimizador ahorra {opt.ahorro_horas_mes:,.1f} h/mes")


if __name__ == "__main__":
    main()
