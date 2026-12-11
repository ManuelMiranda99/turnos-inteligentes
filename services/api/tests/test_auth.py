"""F8: cuentas, aislamiento entre empresas (D-19) y planilla por CSV para RRHH."""

import csv
import io
import uuid

import pytest


SEDE = {"nombre": "Sede de prueba", "lat": 14.612, "lon": -90.533}


@pytest.fixture(scope="module")
def cliente(cliente):
    """El TestClient de conftest.py (uno por proceso, por MCP de F4), sin su token por defecto:
    aquí cada petición manda la cuenta que le toca."""
    token = cliente.headers.pop("Authorization", None)
    yield cliente
    if token:
        cliente.headers["Authorization"] = token


def _correo() -> str:
    return f"rrhh-{uuid.uuid4().hex[:8]}@ejemplo.com"


def _registrar(cliente, correo: str | None = None, contrasena: str = "una-contrasena-larga") -> dict:
    r = cliente.post("/auth/registro", json={"correo": correo or _correo(), "contrasena": contrasena,
                                             "nombre_organizacion": "Organización de prueba"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _empresa(cliente, h: dict) -> int:
    r = cliente.post("/empresas", json=SEDE, headers=h)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _csv(filas: list[dict]) -> bytes:
    salida = io.StringIO()
    w = csv.DictWriter(salida, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
    return salida.getvalue().encode("utf-8")


def _subir(cliente, empresa_id: int, h: dict, contenido: bytes):
    return cliente.post(f"/empresas/{empresa_id}/trabajadores/csv", headers=h,
                        files={"archivo": ("planilla.csv", contenido, "text/csv")})


# --- Cuentas ---

def test_registro_token_y_yo(cliente):
    correo = _correo()
    r = cliente.post("/auth/registro", json={"correo": correo.upper(), "contrasena": "una-contrasena-larga",
                                             "nombre_organizacion": "Acme"})
    assert r.status_code == 201
    assert r.json()["usuario"]["correo"] == correo                 # se guarda en minúsculas

    tok = cliente.post("/auth/token", data={"username": correo, "password": "una-contrasena-larga"})
    assert tok.status_code == 200 and tok.json()["token_type"] == "bearer"
    yo = cliente.get("/auth/yo", headers={"Authorization": f"Bearer {tok.json()['access_token']}"})
    assert yo.status_code == 200 and yo.json()["nombre_organizacion"] == "Acme"
    assert "hash_contrasena" not in yo.json()


def test_correo_duplicado_409(cliente):
    correo = _correo()
    _registrar(cliente, correo)
    r = cliente.post("/auth/registro", json={"correo": correo, "contrasena": "otra-contrasena-larga",
                                             "nombre_organizacion": "Otra"})
    assert r.status_code == 409


def test_contrasena_corta_422(cliente):
    r = cliente.post("/auth/registro", json={"correo": _correo(), "contrasena": "corta", "nombre_organizacion": "X"})
    assert r.status_code == 422


def test_inicio_de_sesion_incorrecto_401_generico(cliente):
    correo = _correo()
    _registrar(cliente, correo)
    mala = cliente.post("/auth/token", data={"username": correo, "password": "no-es-la-contrasena"})
    no_existe = cliente.post("/auth/token", data={"username": _correo(), "password": "no-es-la-contrasena"})
    assert mala.status_code == no_existe.status_code == 401
    assert mala.json() == no_existe.json()                          # no revela si el correo tiene cuenta


def test_token_invalido_401_y_sin_token_no_hay_yo(cliente):
    assert cliente.get("/auth/yo").status_code == 401
    assert cliente.get("/auth/yo", headers={"Authorization": "Bearer basura"}).status_code == 401
    assert cliente.get("/empresas", headers={"Authorization": "Bearer basura"}).status_code == 401


# --- Aislamiento ---

def test_usuario_b_no_ve_la_empresa_de_a(cliente):
    a, b = _registrar(cliente), _registrar(cliente)
    emp = _empresa(cliente, a)
    assert cliente.get(f"/empresas/{emp}", headers=a).status_code == 200
    for metodo, ruta in [("get", ""), ("get", "/trabajadores"), ("get", "/diagnostico"),
                         ("post", "/datos-prueba"), ("delete", "")]:
        r = getattr(cliente, metodo)(f"/empresas/{emp}{ruta}", headers=b)
        assert r.status_code == 404, (metodo, ruta, r.status_code)
    assert cliente.post(f"/empresas/{emp}/optimizar", json={}, headers=b).status_code == 404
    assert emp not in [e["id"] for e in cliente.get("/empresas", headers=b).json()]
    assert emp in [e["id"] for e in cliente.get("/empresas", headers=a).json()]
    # sin cuenta, la privada tampoco existe; y no se puede crear empresas
    assert cliente.get(f"/empresas/{emp}").status_code == 404
    assert cliente.post("/empresas", json=SEDE).status_code == 401
    assert cliente.get(f"/empresas/{emp}", headers=a).status_code == 200    # B no la borró


def test_publica_legible_sin_token_y_no_modificable(cliente):
    publicas = [e for e in cliente.get("/empresas").json() if e["publica"]]
    assert len(publicas) == 1, "la API crea la empresa demo al arrancar"
    demo = publicas[0]
    assert demo["n_trabajadores"] == 200
    assert cliente.get(f"/empresas/{demo['id']}").status_code == 200
    assert cliente.get(f"/empresas/{demo['id']}/trabajadores").status_code == 200

    otro = _registrar(cliente)
    assert cliente.delete(f"/empresas/{demo['id']}").status_code == 401
    assert cliente.delete(f"/empresas/{demo['id']}", headers=otro).status_code == 403
    assert cliente.post(f"/empresas/{demo['id']}/datos-prueba", headers=otro).status_code == 403
    r = _subir(cliente, demo["id"], otro, _csv([{"codigo": "X1", "zona": "Mixco", "salario_mensual": "5000",
                                                 "hora_entrada": "08:00"}]))
    assert r.status_code == 403
    assert cliente.get(f"/empresas/{demo['id']}").json()["n_trabajadores"] == 200


# --- Planilla por CSV ---

def test_plantilla_csv(cliente):
    r = cliente.get("/plantilla.csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    filas = list(csv.DictReader(io.StringIO(r.text)))
    assert len(filas) == 3 and {"codigo", "zona", "lat", "lon", "hora_entrada"} <= set(filas[0])
    # la plantilla tal cual se puede subir
    h = _registrar(cliente)
    assert _subir(cliente, _empresa(cliente, h), h, r.content).json() == {"importados": 3, "errores": []}


def test_csv_sin_lat_lon_usa_la_zona(cliente):
    h = _registrar(cliente)
    emp = _empresa(cliente, h)
    contenido = _csv([
        {"codigo": "A1", "zona": "zona 15", "lat": "", "lon": "", "salario_mensual": "9000", "hora_entrada": "08:00"},
        {"codigo": "A2", "zona": "San Miguel PETAPA", "lat": "", "lon": "", "salario_mensual": "5000",
         "hora_entrada": "07:30"},
        {"codigo": "A3", "zona": "Mixco", "lat": "14.6331234", "lon": "-90.6061234", "salario_mensual": "5500",
         "hora_entrada": "07:00"},
    ])
    r = _subir(cliente, emp, h, contenido)
    assert r.status_code == 200 and r.json() == {"importados": 3, "errores": []}
    t = {x["codigo"]: x for x in cliente.get(f"/empresas/{emp}/trabajadores", headers=h).json()}
    assert t["A1"]["zona"] == "Zona 15" and t["A1"]["ubicacion_aproximada"]
    assert t["A2"]["zona"] == "San Miguel Petapa"
    assert abs(t["A1"]["lat"] - 14.60) < 0.02 and abs(t["A1"]["lon"] + 90.49) < 0.02     # dentro del radio
    assert not t["A3"]["ubicacion_aproximada"] and (t["A3"]["lat"], t["A3"]["lon"]) == (14.633, -90.606)
    # reproducible: la misma planilla da los mismos puntos
    _subir(cliente, emp, h, contenido)
    t2 = {x["codigo"]: x for x in cliente.get(f"/empresas/{emp}/trabajadores", headers=h).json()}
    assert (t2["A1"]["lat"], t2["A1"]["lon"]) == (t["A1"]["lat"], t["A1"]["lon"])


def test_csv_con_fila_mala_no_importa_nada(cliente):
    h = _registrar(cliente)
    emp = _empresa(cliente, h)
    cliente.post(f"/empresas/{emp}/datos-prueba", params={"n": 5}, headers=h)
    r = _subir(cliente, emp, h, _csv([
        {"codigo": "B1", "zona": "Mixco", "salario_mensual": "5000", "hora_entrada": "08:00"},
        {"codigo": "B2", "zona": "Narnia", "salario_mensual": "5000", "hora_entrada": "08:00"},
        {"codigo": "B3", "zona": "Zona 1", "salario_mensual": "-1", "hora_entrada": "25:00"},
    ]))
    assert r.status_code == 422
    errores = {(e["fila"], e["campo"]) for e in r.json()["errores"]}
    assert errores == {(3, "zona"), (4, "salario_mensual"), (4, "hora_entrada")}
    assert r.json()["importados"] == 0
    assert cliente.get(f"/empresas/{emp}", headers=h).json()["n_trabajadores"] == 5      # quedó como estaba


def test_csv_sin_columna_obligatoria(cliente):
    h = _registrar(cliente)
    r = _subir(cliente, _empresa(cliente, h), h, _csv([{"codigo": "C1", "zona": "Mixco"}]))
    assert r.status_code == 422
    assert {e["campo"] for e in r.json()["errores"]} == {"salario_mensual", "hora_entrada"}


def test_borrar_cuenta_borra_todo(cliente):
    correo = _correo()
    h = _registrar(cliente, correo)
    emp = _empresa(cliente, h)
    cliente.post(f"/empresas/{emp}/datos-prueba", params={"n": 3}, headers=h)
    assert cliente.delete("/auth/yo", headers=h).status_code == 204
    assert cliente.get("/auth/yo", headers=h).status_code == 401          # el token ya no sirve
    assert cliente.post("/auth/token", data={"username": correo, "password": "una-contrasena-larga"}).status_code == 401
    otro = _registrar(cliente, correo)                                     # el correo queda libre
    assert cliente.get(f"/empresas/{emp}", headers=otro).status_code == 404

    from app.db import SessionLocal
    from app.modelos import Empresa, Trabajador

    with SessionLocal() as db:
        assert db.get(Empresa, emp) is None
        assert db.query(Trabajador).filter_by(empresa_id=emp).count() == 0


def test_csv_incoherente_y_mensajes_en_espanol(cliente):
    h = _registrar(cliente)
    emp = _empresa(cliente, h)
    base = {"codigo": "C1", "zona": "Mixco", "salario_mensual": "5000", "hora_entrada": "08:00",
            "ventana_inicio": "07:00", "ventana_fin": "09:00", "puede_teletrabajar": "sí",
            "dias_teletrabajo_max": "2", "dias_teletrabajo_actuales": "1", "area": "Ventas"}
    casos = {
        "hora_entrada": {"hora_entrada": "10:00"},                                   # fuera de su ventana
        "dias_teletrabajo_actuales": {"dias_teletrabajo_max": "1", "dias_teletrabajo_actuales": "3"},
        "puede_teletrabajar": {"puede_teletrabajar": "no"},                          # con días de casa
        "ventana_fin": {"ventana_inicio": "09:00", "ventana_fin": "07:00"},
    }
    for campo, cambio in casos.items():
        r = _subir(cliente, emp, h, _csv([{**base, **cambio}]))
        assert r.status_code == 422 and r.json()["errores"][0]["campo"] == campo, (campo, r.text)
    r = _subir(cliente, emp, h, _csv([{**base, "salario_mensual": "-5"}]))
    assert r.json()["errores"][0]["mensaje"] == "Debe ser mayor que 0"
    # Excel guarda 8:00 sin el cero
    assert _subir(cliente, emp, h, _csv([{**base, "hora_entrada": "8:00", "ventana_inicio": "7:00"}])).status_code == 200


def test_tope_de_planilla(cliente):
    from app import servicio

    h = _registrar(cliente)
    emp = _empresa(cliente, h)
    tope = servicio.MAX_TRABAJADORES
    assert cliente.post(f"/empresas/{emp}/datos-prueba", params={"n": tope + 1}, headers=h).status_code == 422
    filas = [{"codigo": f"X{i}", "zona": "Mixco", "salario_mensual": "5000", "hora_entrada": "08:00"}
             for i in range(tope + 1)]
    r = _subir(cliente, emp, h, _csv(filas))
    assert r.status_code == 422 and "máximo" in r.json()["errores"][-1]["mensaje"]
    assert cliente.get(f"/empresas/{emp}", headers=h).json()["n_trabajadores"] == 0      # no importó nada
