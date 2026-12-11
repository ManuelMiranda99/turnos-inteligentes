from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response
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
router_planilla = APIRouter(tags=["empresas y trabajadores"])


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
    e = servicio.empresa_visible(db, empresa_id, usuario, escribir=True)
    servicio.exigir_tope(len(e.trabajadores) + 1)
    if errores := servicio.incoherencias(datos):
        raise HTTPException(422, "; ".join(m for _, m in errores))
    t = servicio.trabajador_desde_entrada(empresa_id, datos)
    db.add(t)
    db.commit()
    return t


@router.post("/{empresa_id}/datos-prueba", response_model=E.EmpresaOut)
def datos_prueba(empresa_id: int, n: int = Query(100, ge=1, le=servicio.MAX_TRABAJADORES), semilla: int = 42,
                 reemplazar: bool = True,
                 usuario: Usuario | None = Depends(usuario_opcional), db: Session = Depends(get_session)):
    """Genera `n` trabajadores sintéticos reproducibles (misma semilla = mismos datos)."""
    e = servicio.empresa_visible(db, empresa_id, usuario, escribir=True)
    servicio.exigir_tope(n + (0 if reemplazar else len(e.trabajadores)))
    if reemplazar:
        e.trabajadores.clear()
    for d in generar_trabajadores(n, semilla):
        e.trabajadores.append(Trabajador(**d))
    db.commit()
    return _out(e)


@router.post("/{empresa_id}/trabajadores/csv", response_model=E.ResultadoCSV,
             responses={422: {"model": E.ResultadoCSV, "description": "Errores por fila; no se importó nada"}})
async def cargar_csv(empresa_id: int, archivo: UploadFile, reemplazar: bool = True, semilla: int = 42,
                     usuario: Usuario | None = Depends(usuario_opcional), db: Session = Depends(get_session)):
    """Planilla en CSV (descargar `GET /plantilla.csv`). `lat`/`lon` son opcionales: si faltan, se usa un punto
    dentro de la zona (reproducible con `semilla`). Si alguna fila tiene errores no se importa nada."""
    e = servicio.empresa_visible(db, empresa_id, usuario, escribir=True)
    try:
        texto = (await archivo.read()).decode("utf-8-sig")
    except UnicodeDecodeError:
        error = E.ErrorFila(fila=1, campo="", mensaje="El archivo debe estar en UTF-8 (en Excel: CSV UTF-8)")
        return JSONResponse(E.ResultadoCSV(importados=0, errores=[error]).model_dump(), status_code=422)
    nuevos, errores = servicio.importar_planilla(texto, empresa_id, semilla)
    if not errores and not reemplazar and len(e.trabajadores) + len(nuevos) > servicio.MAX_TRABAJADORES:
        errores = [E.ErrorFila(fila=1, campo="", mensaje=(
            f"Con esta carga la planilla tendría {len(e.trabajadores) + len(nuevos):,} personas; "
            f"el máximo es {servicio.MAX_TRABAJADORES:,}."))]
    if errores:
        return JSONResponse(E.ResultadoCSV(importados=0, errores=errores).model_dump(), status_code=422)
    if reemplazar:
        e.trabajadores.clear()
    e.trabajadores.extend(nuevos)
    db.commit()
    return E.ResultadoCSV(importados=len(nuevos))


@router_planilla.get("/plantilla.csv", response_class=Response,
                     responses={200: {"content": {"text/csv": {}}, "description": "Plantilla con 3 filas de ejemplo"}})
def plantilla():
    """Plantilla de la planilla para RRHH: encabezados y 3 filas de ejemplo (lat/lon opcionales)."""
    return Response(servicio.plantilla_csv(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="plantilla_trabajadores.csv"'})
