"""Interfaz mínima de Turnos Inteligentes (Streamlit). Toda la lógica vive en la API."""

from __future__ import annotations

import os

import httpx
import pandas as pd
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8000")
cliente = httpx.Client(base_url=API, timeout=120)

st.set_page_config(page_title="Turnos Inteligentes", layout="wide")
st.title("Turnos Inteligentes")
st.caption("Cuánto le cuesta el tráfico a tu planilla y qué horarios lo reducen. Datos de prueba.")

# --- Empresa ----------------------------------------------------------------
empresas = cliente.get("/empresas").json()
with st.sidebar:
    st.header("Empresa")
    sedes = cliente.get("/empresas/sedes-de-prueba").json()
    sede = st.selectbox("Crear desde sede de prueba", sedes, format_func=lambda s: s["nombre"])
    n = st.number_input("Trabajadores de prueba", 10, 1000, 100, step=10)
    semilla = st.number_input("Semilla", 0, 9999, 42)
    if st.button("Crear empresa con datos de prueba"):
        e = cliente.post("/empresas", json=sede).json()
        cliente.post(f"/empresas/{e['id']}/datos-prueba", params={"n": n, "semilla": semilla})
        st.rerun()
    if not empresas:
        st.info("Crea una empresa para empezar.")
        st.stop()
    empresa = st.selectbox("Empresa activa", empresas, format_func=lambda e: f"{e['nombre']} ({e['n_trabajadores']})")

eid = empresa["id"]
tab_datos, tab_diag, tab_opt, tab_chat = st.tabs(["Trabajadores", "Diagnóstico", "Antes / después", "Agente"])

with tab_datos:
    trabajadores = pd.DataFrame(cliente.get(f"/empresas/{eid}/trabajadores").json())
    if not trabajadores.empty:
        st.map(pd.concat([trabajadores[["lat", "lon"]].assign(tipo="trabajador"),
                          pd.DataFrame([{"lat": empresa["lat"], "lon": empresa["lon"], "tipo": "sede"}])]),
               size=40)
        st.dataframe(trabajadores, use_container_width=True, hide_index=True)
    archivo = st.file_uploader("Cargar CSV de trabajadores", type="csv")
    if archivo and st.button("Reemplazar con el CSV"):
        r = cliente.post(f"/empresas/{eid}/trabajadores/csv", files={"archivo": archivo.getvalue()})
        st.write(r.json())

with tab_diag:
    r = cliente.get(f"/empresas/{eid}/diagnostico")
    if r.status_code != 200:
        st.error(r.json().get("detail"))
    else:
        d = r.json()
        res = d["resumen"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Costo mensual", f"Q{res['costo_mes_total_q']:,.0f}")
        c2.metric("Horas perdidas al mes", f"{res['horas_mes_total']:,.0f} h")
        c3.metric("Con cobertura", f"{res['n_con_cobertura']} / {res['n_trabajadores']}")
        st.caption(f"Fuente del pronóstico: {res['fuente_pronostico']}")
        for a in res["advertencias"]:
            st.warning(a)
        df = pd.DataFrame(d["trabajadores"])
        st.bar_chart(df.groupby("zona")["costo_mes_q"].sum())
        st.dataframe(df.drop(columns=["tramos_ida", "tramos_vuelta"]), use_container_width=True, hide_index=True)

with tab_opt:
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Optimizar horarios")
        paso = st.select_slider("Paso (min)", [10, 15, 30, 60], 30)
        tele = st.checkbox("Usar días de teletrabajo permitidos")
        minimo = st.slider("Mínimo presente a las 09:00", 0.0, 1.0, 0.8)
        if st.button("Optimizar"):
            st.session_state["comp"] = cliente.post(f"/empresas/{eid}/optimizar", json={
                "paso_min": paso, "usar_teletrabajo": tele,
                "restricciones": [{"hora": "09:00", "minimo": minimo}]}).json()
    with col2:
        st.subheader("¿Qué pasa si…?")
        zona = st.text_input("Zona (vacío = todas)")
        hora = st.text_input("Nueva hora de entrada (HH:MM, vacío = igual)")
        dias = st.number_input("Días de teletrabajo", 0, 5, 0)
        if st.button("Evaluar escenario"):
            cambio = {"zona": zona or None, "hora_entrada": hora or None, "dias_teletrabajo": dias}
            st.session_state["comp"] = cliente.post(f"/empresas/{eid}/escenarios", json={
                "nombre": "Escenario", "cambios": [cambio]}).json()
    comp = st.session_state.get("comp")
    if comp and "ahorro_mes_q" in comp:
        st.metric(comp["nombre"], f"Q{comp['escenario_costo_mes_q']:,.0f}/mes",
                  delta=f"-Q{comp['ahorro_mes_q']:,.0f}", delta_color="inverse")
        st.bar_chart(pd.DataFrame({"Q/mes": [comp["base_costo_mes_q"], comp["escenario_costo_mes_q"]]},
                                  index=["Actual", comp["nombre"]]))
    elif comp:
        st.error(comp)

with tab_chat:
    st.info("El agente se implementa en la fase F4 (docs/PLAN.md).")
    pregunta = st.chat_input("Ej.: ¿cuánto ahorramos si todo Mixco entra a las 7:00?")
    if pregunta:
        r = cliente.post("/chat", json={"empresa_id": eid, "mensaje": pregunta})
        st.chat_message("assistant").write(r.json().get("respuesta") or r.json().get("detail"))
