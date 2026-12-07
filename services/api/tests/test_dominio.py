from app.dominio.cobertura import corredores, tramos_en_ruta
from app.dominio.costo import ParametrosCosto, costo_viaje_q
from app.dominio.generador import generar_trabajadores
from app.dominio.tiempo import a_hhmm, a_min, candidatos


def test_tiempo():
    assert a_min("07:30") == 450
    assert a_hhmm(450) == "07:30"
    assert candidatos("07:00", "08:00", 30) == ["07:00", "07:30", "08:00"]


def test_costo_una_hora():
    p = ParametrosCosto.desde_config()
    salario = p.horas_trabajadas_mes * 20          # Q20/h
    esperado = 1 * p.fraccion_valor_tiempo * 20 + 1 * p.consumo_gal_h * p.precio_galon_q
    assert abs(costo_viaje_q(3600, salario, p) - esperado) < 1e-6
    assert costo_viaje_q(-100, salario, p) == 0


def test_cobertura_sentido():
    roosevelt = next(c for c in corredores() if c.id == "c1_roosevelt")
    ruta = [tuple(p) for p in roosevelt.puntos]
    assert [t.route_id for t in tramos_en_ruta(ruta)] == ["c1_roosevelt_entrada"]
    assert [t.route_id for t in tramos_en_ruta(ruta[::-1])] == ["c1_roosevelt_salida"]


def test_ruta_lejana_sin_cobertura():
    assert tramos_en_ruta([(14.80, -90.30), (14.81, -90.29)]) == []


def test_generador_reproducible():
    a, b = generar_trabajadores(20, semilla=7), generar_trabajadores(20, semilla=7)
    assert a == b and len(a) == 20
    assert all(t["ventana_inicio"] <= t["hora_entrada"] <= t["ventana_fin"] for t in a)


def test_optimizador_no_mueve_sin_ahorro():
    from app.dominio.diagnostico import Viaje
    from app.dominio.optimizador import TrabajadorOpt, optimizar
    from app.dominio.rutas import Ruta

    ruta = Ruta(((14.80, -90.30), (14.81, -90.29)), 1500, 180, aproximada=True)   # fuera de corredores
    t = TrabajadorOpt(1, "Ventas", 5000, "08:00", ("07:00", "09:00"), 0, Viaje(ruta, ruta, (), ()))
    elegido = optimizar([t], [], 30, ParametrosCosto.desde_config())
    assert elegido[1].hora == "08:00"


# --- F3: perfil sintético para probar métricas y optimizador sin depender de los datos -------------------

def _perfil_sintetico():
    """Ida congestionada de 06:00 a 07:59 (20 min) y vuelta suave; el viernes (dow 4) es el peor día.
    p25 = 0.5 × media y p75 = 1.5 × media."""
    import pandas as pd

    filas = []
    for dow in range(5):
        factor = 1 + 0.25 * dow
        for minuto in range(300, 1260, 10):
            ida = (1200 if 360 <= minuto < 480 else 120) * factor
            vuelta = 300 * factor
            for rid, r in (("x_ida", ida), ("x_vuelta", vuelta)):
                filas.append({"route_id": rid, "dow": dow, "minuto": minuto,
                              "retraso_s": r, "p25_s": 0.5 * r, "p75_s": 1.5 * r, "n": 3})
    return pd.DataFrame(filas)


def _viaje_sintetico(libre_s: float = 1500):
    from app.dominio.cobertura import Tramo
    from app.dominio.diagnostico import Viaje
    from app.dominio.rutas import Ruta

    ruta = Ruta(((14.6, -90.5), (14.61, -90.51)), 10000, libre_s, aproximada=True)
    return Viaje(ruta, ruta, (Tramo("x_ida", 1.0),), (Tramo("x_vuelta", 1.0),))


def test_metricas_colchon_y_minutos_libres():
    from app.dominio import pronostico
    from app.dominio.diagnostico import evaluar

    p = ParametrosCosto.desde_config()
    with pronostico.usando(_perfil_sintetico()):
        r = evaluar(_viaje_sintetico(1500), 6000, "08:10", 0, p)   # sale de casa 07:05–07:25: congestionada
    medias = [1200 * (1 + 0.25 * d) for d in range(5)]
    assert r.minutos_libres == 25.0
    assert abs(r.colchon_min - sum(0.5 * m for m in medias) / 5 / 60) < 0.01   # p75 − media de la ida
    assert r.horas_mes_p25 <= r.horas_mes <= r.horas_mes_p75


def _trabajador_sintetico(id_: int = 1, hora: str = "07:30", ventana=("07:00", "09:00"), area: str = "Ventas",
                          dias_tele: int = 0, salario: float = 6000):
    from app.dominio.optimizador import TrabajadorOpt

    return TrabajadorOpt(id_, area, salario, hora, ventana, dias_tele, _viaje_sintetico())


def test_optimizador_minimiza_horas_y_respeta_umbral_en_minutos():
    from app.dominio import pronostico
    from app.dominio.diagnostico import evaluar
    from app.dominio.optimizador import optimizar

    p = ParametrosCosto.desde_config()
    t = _trabajador_sintetico()
    with pronostico.usando(_perfil_sintetico()):
        base = evaluar(t.viaje, t.salario, t.hora_actual, 0, p).horas_mes
        elegido = optimizar([t], [], 30, p)                       # umbral por defecto (minutos)
        assert elegido[1].hora != "07:30"
        assert elegido[1].resultado.horas_mes < base
        ahorro_min = (base - elegido[1].resultado.horas_mes) * 60
        quieto = optimizar([t], [], 30, p, ahorro_minimo_min=ahorro_min + 1)
        assert quieto[1].hora == "07:30"                           # por debajo del umbral no se mueve


def test_teletrabajo_elige_los_dias_mas_caros():
    from app.dominio import pronostico
    from app.dominio.diagnostico import evaluar

    p = ParametrosCosto.desde_config()
    with pronostico.usando(_perfil_sintetico()):
        sin = evaluar(_viaje_sintetico(), 6000, "08:10", 0, p)
        con = evaluar(_viaje_sintetico(), 6000, "08:10", 2, p)
    assert con.dias_en_casa == (3, 4)                    # jueves y viernes: los de más retraso
    assert con.horas_viaje_mes == round(sin.horas_viaje_mes * 3 / 5, 2)   # 2/5 menos días presenciales
    # en casa los días caros ahorra más que 2/5 de sus horas
    assert con.horas_mes < sin.horas_mes * 3 / 5
    assert sin.dias_en_casa == ()


def test_teletrabajo_sin_cobertura_ahorra_viaje_no_trafico():
    from app.dominio.diagnostico import Viaje, evaluar
    from app.dominio.rutas import Ruta

    p = ParametrosCosto.desde_config()
    ruta = Ruta(((14.80, -90.30), (14.81, -90.29)), 1500, 1800, aproximada=True)   # fuera de corredores
    viaje = Viaje(ruta, ruta, (), ())
    sin, con = evaluar(viaje, 5000, "08:00", 0, p), evaluar(viaje, 5000, "08:00", 2, p)
    assert sin.horas_mes == con.horas_mes == 0                     # sin tráfico medido
    assert sin.horas_viaje_mes - con.horas_viaje_mes == round(2 * 1800 * 2 / 3600 * p.dias_habiles_mes / 5, 2)


def _plantilla(n: int = 6, hora: str = "07:30", area: str = "Ventas"):
    return [_trabajador_sintetico(i, hora=hora, area=area) for i in range(1, n + 1)]


def _optimizar_sintetico(ts, restricciones=(), **kw):
    from app.dominio import pronostico
    from app.dominio.diagnostico import evaluar
    from app.dominio.optimizador import optimizar

    p = ParametrosCosto.desde_config()
    with pronostico.usando(_perfil_sintetico()):
        base = {t.id: evaluar(t.viaje, t.salario, t.hora_actual, t.dias_tele, p).horas_mes for t in ts}
        avisos: list[str] = []
        elegido = optimizar(ts, list(restricciones), 30, p, avisos=avisos, **kw)
    return base, elegido, avisos


def test_nadie_empeora_y_total_no_sube():
    base, elegido, _ = _optimizar_sintetico(_plantilla(), [{"area": "Ventas", "hora": "07:30", "minimo": 0.8}])
    assert all(elegido[i].resultado.horas_mes <= base[i] + 1e-9 for i in base)
    assert sum(o.resultado.horas_mes for o in elegido.values()) <= sum(base.values())


def test_restriccion_cobertura_minima_por_area():
    from app.dominio.tiempo import a_min

    _, elegido, avisos = _optimizar_sintetico(_plantilla(), [{"area": "Ventas", "hora": "07:30", "minimo": 0.8}])
    assert sum(a_min(o.hora) <= a_min("07:30") for o in elegido.values()) >= 5      # techo(0.8 × 6)
    assert not avisos


def test_restriccion_cambio_maximo():
    from app.dominio.tiempo import a_min

    _, libre, _ = _optimizar_sintetico(_plantilla(2))
    assert any(abs(a_min(o.hora) - a_min("07:30")) > 30 for o in libre.values())   # sin límite se aleja más
    _, elegido, _ = _optimizar_sintetico(_plantilla(2), cambio_max_min=30)
    assert all(abs(a_min(o.hora) - a_min("07:30")) <= 30 for o in elegido.values())


def test_restriccion_areas_fijas():
    ts = _plantilla(3) + [_trabajador_sintetico(10, area="Operaciones")]
    _, elegido, _ = _optimizar_sintetico(ts, areas_fijas=["Ventas"])
    assert all(elegido[i].hora == "07:30" for i in (1, 2, 3))
    assert elegido[10].hora != "07:30"


def test_restriccion_capacidad_por_franja():
    from collections import Counter

    base, elegido, avisos = _optimizar_sintetico(_plantilla(5), max_por_franja=2)
    assert max(Counter(o.hora for o in elegido.values()).values()) <= 2
    assert all(elegido[i].resultado.horas_mes <= base[i] + 1e-9 for i in base)      # sin empeorar a nadie
    assert not avisos


def test_capacidad_imposible_avisa_y_no_fuerza():
    _, elegido, avisos = _optimizar_sintetico(_plantilla(3), max_por_franja=1, areas_fijas=["Ventas"])
    assert all(o.hora == "07:30" for o in elegido.values())
    assert avisos and "Capacidad" in avisos[0] and "ventana" in avisos[0]


def test_llegada_a_segundo_corredor_depende_de_hora_salida():
    """F1: el retraso de cada corredor se consulta a la hora de llegada (no de salida de casa)."""
    import numpy as np
    import pandas as pd

    from app.dominio import cobertura, pronostico
    from app.dominio.cobertura import Corredor, tramos_en_ruta
    from app.dominio.diagnostico import _retraso_s
    from app.dominio.rutas import Ruta

    lons = np.linspace(-90.60, -90.40, 201)
    puntos = tuple((14.6, float(lon)) for lon in lons)
    dur_total = 40 * 60  # 40 min, velocidad uniforme
    seg = dur_total / (len(puntos) - 1)
    ruta = Ruta(puntos, 20000, dur_total, False, tuple([seg] * (len(puntos) - 1)))
    corredor_a = Corredor("a", "A", np.array([(14.6, lon) for lon in np.linspace(-90.59, -90.57, 20)]))
    corredor_b = Corredor("b", "B", np.array([(14.6, lon) for lon in np.linspace(-90.46, -90.44, 20)]))

    real = cobertura.corredores
    cobertura.corredores.cache_clear()
    cobertura.corredores = lambda: (corredor_a, corredor_b)  # type: ignore[assignment]
    try:
        tramos = tuple(tramos_en_ruta(ruta))
        ids = {t.route_id for t in tramos}
        assert "a_entrada" in ids and "b_entrada" in ids
        t_b = next(t for t in tramos if t.route_id == "b_entrada")
        # B queda ~70% de la ruta: llegar ahí toma ~28 min, no 0.
        assert 20 * 60 < t_b.offset_libre_s < 35 * 60

        filas = []
        for minuto in range(300, 600, 10):
            # A siempre 600 s; B solo se congestiona desde 07:00.
            for rid, retraso in (("a_entrada", 600), ("b_entrada", 1200 if minuto >= 420 else 0)):
                filas.append({"route_id": rid, "dow": 0, "minuto": minuto,
                              "retraso_s": retraso, "p25_s": retraso * 0.5, "p75_s": retraso * 1.5, "n": 3})
        perfil = pd.DataFrame(filas)
        with pronostico.usando(perfil):
            # Sale 06:00: llega a B ~06:28 (franja 06:20, B=0). Sale 06:40: llega a B ~07:08 (07:00, B=1200).
            r_0600 = _retraso_s(tramos, 0, 6 * 60)
            r_0640 = _retraso_s(tramos, 0, 6 * 60 + 40)
        assert r_0600 is not None and r_0640 is not None
        assert r_0640 > r_0600
        # La diferencia la aporta B (llega en otra franja), no A (constante).
        assert r_0640 - r_0600 > 600
    finally:
        cobertura.corredores = real
        cobertura.corredores.cache_clear()


def test_preparar_viaje_usa_duraciones_de_osrm(monkeypatch):
    """F1/T4: `preparar_viaje` debe pasar la `Ruta` completa a `tramos_en_ruta`, para que el
    offset se calcule con las duraciones de OSRM y no a 30 km/h en línea recta."""
    import numpy as np

    from app.dominio import cobertura, diagnostico
    from app.dominio.cobertura import Corredor
    from app.dominio.rutas import Ruta

    puntos = tuple((14.6, float(lon)) for lon in np.linspace(-90.60, -90.40, 201))
    duraciones = tuple([60.0] * 100 + [1.0] * 100)
    ruta = Ruta(puntos, 20_000, sum(duraciones), False, duraciones)
    corredor = Corredor("b", "B", np.array([(14.6, lon) for lon in np.linspace(-90.46, -90.44, 20)]))
    monkeypatch.setattr(diagnostico, "obtener_ruta", lambda o, d: ruta)
    monkeypatch.setattr(cobertura, "corredores", lambda: (corredor,))
    t = diagnostico.preparar_viaje((0, 0), (0, 0)).tramos_ida[0]
    assert t.offset_libre_s == ruta.offset_libre_s(t.idx_inicio)


def test_obtener_ruta_usa_la_cache_de_la_demo_antes_de_osrm(monkeypatch):
    """F1/T7: las rutas de `config/rutas_demo.json` se sirven sin llamar a OSRM (aunque OSRM_URL exista)."""
    import json

    from app.config import CONFIG_DIR
    from app.dominio import rutas

    def sin_osrm(origen, destino):
        raise AssertionError("la caché de la demo debió resolver la ruta sin llamar a OSRM")

    monkeypatch.setattr(rutas, "_ruta_osrm", sin_osrm)
    monkeypatch.setattr(rutas, "OSRM_URL", "http://osrm:5000")
    rutas.limpiar_cache()
    try:
        rutas_demo = json.loads((CONFIG_DIR / "rutas_demo.json").read_text(encoding="utf-8"))["rutas"]
        r0 = rutas_demo[0]
        ruta = rutas.obtener_ruta(tuple(r0["origen"]), tuple(r0["destino"]))
        assert ruta.aproximada is False
        assert ruta.distancia_m == r0["distancia_m"]
        assert len(ruta.puntos) == len(r0["puntos"])
    finally:
        rutas.limpiar_cache()
