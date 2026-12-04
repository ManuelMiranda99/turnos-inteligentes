"""D-25: migraciones con Alembic. Cada prueba usa su propia base SQLite temporal."""

import pytest
from sqlalchemy import create_engine, inspect, text

from app.db import Base, MIGRACIONES, migrar


@pytest.fixture
def motor(tmp_path):
    m = create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    yield m
    m.dispose()


def _version(m) -> str:
    with m.connect() as c:
        return c.execute(text("select version_num from alembic_version")).scalar_one()


def _ultima() -> str:
    from alembic.script import ScriptDirectory

    return ScriptDirectory(str(MIGRACIONES)).get_current_head()


def test_base_nueva_queda_en_la_ultima_migracion(motor):
    migrar(motor=motor)
    migrar(motor=motor)                                   # idempotente: arrancar dos veces no falla
    assert _version(motor) == _ultima()
    assert {"empresas", "trabajadores"} <= set(inspect(motor).get_table_names())


def test_modelos_y_migraciones_coinciden(motor):
    """Si falla, cambiaste app/modelos.py sin migración: scripts/nueva_migracion.py."""
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app import modelos  # noqa: F401

    migrar(motor=motor)
    with motor.connect() as c:
        diferencias = compare_metadata(MigrationContext.configure(c, opts={"compare_type": True}), Base.metadata)
    assert diferencias == []


def test_adopta_base_de_antes_de_f3_sin_perder_datos(motor):
    """Base creada con create_all antes de F3 (sin alembic_version ni dias_teletrabajo_actuales)."""
    with motor.begin() as c:
        c.execute(text("create table empresas (id integer primary key, nombre varchar(120) not null, "
                       "lat float not null, lon float not null)"))
        c.execute(text(
            "create table trabajadores (id integer primary key, empresa_id integer not null references empresas(id) "
            "on delete cascade, codigo varchar(40) not null, zona varchar(80) not null, lat float not null, "
            "lon float not null, salario_mensual float not null, hora_entrada varchar(5) not null, "
            "ventana_inicio varchar(5) not null, ventana_fin varchar(5) not null, puede_teletrabajar boolean "
            "not null, dias_teletrabajo_max integer not null, area varchar(60) not null)"))
        c.execute(text("create index ix_trabajadores_empresa_id on trabajadores (empresa_id)"))
        c.execute(text("insert into empresas values (1, 'Demo', 14.6, -90.5)"))
        c.execute(text("insert into trabajadores values (1, 1, 'T0001', 'Mixco', 14.63, -90.6, 5000, '08:00', "
                       "'07:00', '09:00', 1, 2, 'Ventas')"))
    migrar(motor=motor)
    assert _version(motor) == _ultima()
    with motor.connect() as c:
        fila = c.execute(text("select codigo, dias_teletrabajo_actuales from trabajadores")).one()
    assert tuple(fila) == ("T0001", 0)                    # el dato sigue y la columna nueva tiene su valor por defecto


def test_adopta_base_creada_con_create_all_actual(motor):
    """Base de F3 creada con create_all (ya tiene la columna): se marca, no se vuelve a crear nada."""
    from app import modelos  # noqa: F401

    Base.metadata.create_all(motor)
    migrar(motor=motor)
    assert _version(motor) == _ultima()


def test_una_sola_cabeza():
    """Dos ramas que crean la misma revisión (p. ej. dos 0003) dejan dos cabezas: renumerar la última en llegar."""
    from alembic.script import ScriptDirectory

    assert len(ScriptDirectory(str(MIGRACIONES)).get_heads()) == 1
