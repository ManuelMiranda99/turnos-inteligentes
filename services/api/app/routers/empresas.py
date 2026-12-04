from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import esquemas as E
from app import servicio
from app.config import cargar_yaml
from app.db import get_session
from app.dominio.generador import generar_trabajadores
from app.modelos import Empresa, Trabajador

router = APIRouter(prefix="/empresas", tags=["empresas y trabajadores"])


def _out(e: Empresa) -> E.EmpresaOut:
    return E.EmpresaOut(id=e.id, nombre=e.nombre, lat=e.lat, lon=e.lon, n_trabajadores=len(e.trabajadores))


@router.get("", response_model=list[E.EmpresaOut])
def listar(db: Session = Depends(get_session)):
    return [_out(e) for e in db.scalars(select(Empresa).order_by(Empresa.id))]


@router.post("", response_model=E.EmpresaOut, status_code=201)
def crear(datos: E.EmpresaIn, db: Session = Depends(get_session)):
    e = Empresa(**datos.model_dump())
    db.add(e)
    db.commit()
    return _out(e)


@router.get("/sedes-de-prueba", response_model=list[E.EmpresaIn])
def sedes_de_prueba():
    """Sedes ficticias en distintas posiciones de la ciudad (config/empresas_prueba.yaml)."""
    return cargar_yaml("empresas_prueba.yaml")["empresas"]


@router.get("/{empresa_id}", response_model=E.EmpresaOut)
def obtener(empresa_id: int, db: Session = Depends(get_session)):
    return _out(servicio.obtener_empresa(db, empresa_id))


@router.delete("/{empresa_id}", status_code=204)
def eliminar(empresa_id: int, db: Session = Depends(get_session)):
    db.delete(servicio.obtener_empresa(db, empresa_id))
    db.commit()


@router.get("/{empresa_id}/trabajadores", response_model=list[E.TrabajadorOut])
def listar_trabajadores(empresa_id: int, db: Session = Depends(get_session)):
    return servicio.obtener_empresa(db, empresa_id).trabajadores


@router.post("/{empresa_id}/trabajadores", response_model=E.TrabajadorOut, status_code=201)
def crear_trabajador(empresa_id: int, datos: E.TrabajadorIn, db: Session = Depends(get_session)):
    servicio.obtener_empresa(db, empresa_id)
    t = servicio.trabajador_desde_entrada(empresa_id, datos)
    db.add(t)
    db.commit()
    return t


@router.post("/{empresa_id}/datos-prueba", response_model=E.EmpresaOut)
def datos_prueba(empresa_id: int, n: int = 100, semilla: int = 42, reemplazar: bool = True,
                 db: Session = Depends(get_session)):
    """Genera `n` trabajadores sintéticos reproducibles (misma semilla = mismos datos)."""
    e = servicio.obtener_empresa(db, empresa_id)
    if reemplazar:
        e.trabajadores.clear()
    for d in generar_trabajadores(n, semilla):
        e.trabajadores.append(Trabajador(**d))
    db.commit()
    return _out(e)


@router.post("/{empresa_id}/trabajadores/csv", response_model=E.EmpresaOut)
async def cargar_csv(empresa_id: int, archivo: UploadFile, reemplazar: bool = True,
                     db: Session = Depends(get_session)):
    """CSV con las columnas de TrabajadorIn (ver data/ejemplo_trabajadores.csv)."""
    e = servicio.obtener_empresa(db, empresa_id)
    filas = list(csv.DictReader(io.StringIO((await archivo.read()).decode("utf-8-sig"))))
    try:
        nuevos = [servicio.trabajador_desde_entrada(empresa_id, E.TrabajadorIn(**f)) for f in filas]
    except ValidationError as err:
        raise HTTPException(422, f"CSV inválido: {err.errors()[:3]}") from err
    if reemplazar:
        e.trabajadores.clear()
    e.trabajadores.extend(nuevos)
    db.commit()
    return _out(e)
