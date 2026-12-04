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
