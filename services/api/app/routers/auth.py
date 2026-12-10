"""Cuentas (F8, D-19): registro, inicio de sesión (OAuth2: botón Authorize de /docs), yo y borrar cuenta."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import esquemas as E
from app.db import get_session
from app.modelos import Usuario
from app.seguridad import crear_token, hashear, usuario_requerido, verificar

router = APIRouter(prefix="/auth", tags=["cuentas"])

# Para no revelar qué correos tienen cuenta, el mismo mensaje y el mismo costo (un bcrypt) en ambos casos
_HASH_FALSO = hashear("contraseña-que-no-existe")


@router.post("/registro", response_model=E.RegistroOut, status_code=201)
def registro(datos: E.RegistroIn, db: Session = Depends(get_session)):
    """Crea la cuenta (correo, contraseña de 10 caracteres o más, organización) y devuelve su token."""
    if db.scalar(select(Usuario).where(Usuario.correo == datos.correo)) is not None:
        raise HTTPException(409, "Ya existe una cuenta con ese correo")
    u = Usuario(correo=datos.correo, hash_contrasena=hashear(datos.contrasena),
                nombre_organizacion=datos.nombre_organizacion.strip())
    db.add(u)
    db.commit()
    return E.RegistroOut(access_token=crear_token(u.id), usuario=E.UsuarioOut.model_validate(u))


@router.post("/token", response_model=E.TokenOut)
def token(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_session)):
    """Inicio de sesión. Formulario OAuth2: `username` = correo, `password` = contraseña."""
    u = db.scalar(select(Usuario).where(Usuario.correo == form.username.strip().lower()))
    if not verificar(form.password, u.hash_contrasena if u else _HASH_FALSO) or u is None:
        raise HTTPException(401, "Correo o contraseña incorrectos", headers={"WWW-Authenticate": "Bearer"})
    return E.TokenOut(access_token=crear_token(u.id))


@router.get("/yo", response_model=E.UsuarioOut)
def yo(usuario: Usuario = Depends(usuario_requerido)):
    return usuario


@router.delete("/yo", status_code=204)
def borrar_cuenta(usuario: Usuario = Depends(usuario_requerido), db: Session = Depends(get_session)):
    """Borra la cuenta y todas sus empresas con sus trabajadores."""
    db.delete(usuario)               # misma sesión que usuario_requerido (FastAPI reutiliza get_session)
    db.commit()
