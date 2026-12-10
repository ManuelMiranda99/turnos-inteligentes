from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app import esquemas as E
from app import servicio
from app.config import cargar_yaml
from app.db import get_session
from app.dominio.generador import generar_trabajadores
from app.modelos import Empresa, Trabajador, Usuario
from app.seguridad import usuario_opcional, usuario_requerido

router = APIRouter(prefix="/empresas", tags=["empresas y trabajadores"])


def _out(e: Empresa) -> E.EmpresaOut:
    return E.EmpresaOut(id=e.id, nombre=e.nombre, lat=e.lat, lon=e.lon, n_trabajadores=len(e.trabajadores),
                        publica=e.publica, creado_en=e.creado_en)


@router.get("", response_model=list[E.EmpresaOut])
def listar(usuario: Usuario | None = Depends(usuario_opcional), db: Session = Depends(get_session)):
    """Empresas públicas (demo) y, con sesión, las propias."""
    visibles = Empresa.publica.is_(True) if usuario is None else or_(Empresa.publica.is_(True),
                                                                     Empresa.usuario_id == usuario.id)
    return [_out(e) for e in db.scalars(select(Empresa).where(visibles).order_by(Empresa.id))]


@router.post("", response_model=E.EmpresaOut, status_code=201)
def crear(datos: E.EmpresaIn, usuario: Usuario = Depends(usuario_requerido), db: Session = Depends(get_session)):
    e = Empresa(**datos.model_dump(), usuario_id=usuario.id)
    db.add(e)
    db.commit()
    return _out(e)


@router.get("/sedes-de-prueba", response_model=list[E.EmpresaIn])
def sedes_de_prueba():
    """Sedes ficticias en distintas posiciones de la ciudad (config/empresas_prueba.yaml)."""
    return cargar_yaml("empresas_prueba.yaml")["empresas"]


@router.get("/{empresa_id}", response_model=E.EmpresaOut)
def obtener(empresa_id: int, usuario: Usuario | None = Depends(usuario_opcional),
            db: Session = Depends(get_session)):
    return _out(servicio.empresa_visible(db, empresa_id, usuario))


@router.delete("/{empresa_id}", status_code=204)
def eliminar(empresa_id: int, usuario: Usuario | None = Depends(usuario_opcional),
             db: Session = Depends(get_session)):
    db.delete(servicio.empresa_visible(db, empresa_id, usuario, escribir=True))
    db.commit()


@router.get("/{empresa_id}/trabajadores", response_model=list[E.TrabajadorOut])
def listar_trabajadores(empresa_id: int, usuario: Usuario | None = Depends(usuario_opcional),
                        db: Session = Depends(get_session)):
    return servicio.empresa_visible(db, empresa_id, usuario).trabajadores


@router.post("/{empresa_id}/trabajadores", response_model=E.TrabajadorOut, status_code=201)
def crear_trabajador(empresa_id: int, datos: E.TrabajadorIn, usuario: Usuario | None = Depends(usuario_opcional),
                     db: Session = Depends(get_session)):
    servicio.empresa_visible(db, empresa_id, usuario, escribir=True)
    t = servicio.trabajador_desde_entrada(empresa_id, datos)
    db.add(t)
    db.commit()
    return t


@router.post("/{empresa_id}/datos-prueba", response_model=E.EmpresaOut)
def datos_prueba(empresa_id: int, n: int = 100, semilla: int = 42, reemplazar: bool = True,
                 usuario: Usuario | None = Depends(usuario_opcional), db: Session = Depends(get_session)):
    """Genera `n` trabajadores sintéticos reproducibles (misma semilla = mismos datos)."""
    e = servicio.empresa_visible(db, empresa_id, usuario, escribir=True)
    if reemplazar:
        e.trabajadores.clear()
    for d in generar_trabajadores(n, semilla):
        e.trabajadores.append(Trabajador(**d))
    db.commit()
    return _out(e)


@router.post("/{empresa_id}/trabajadores/csv", response_model=E.EmpresaOut)
async def cargar_csv(empresa_id: int, archivo: UploadFile, reemplazar: bool = True,
                     usuario: Usuario | None = Depends(usuario_opcional), db: Session = Depends(get_session)):
    """CSV con las columnas de TrabajadorIn (ver data/ejemplo_trabajadores.csv)."""
    e = servicio.empresa_visible(db, empresa_id, usuario, escribir=True)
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
