"""Cuentas (F8, D-19): contraseñas con bcrypt y sesiones con JWT HS256 de 8 h firmados con JWT_SECRET."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app import config
from app.db import get_session
from app.modelos import Usuario

ALGORITMO = "HS256"
DURACION = timedelta(hours=8)

# auto_error=False: sin token no falla aquí; cada ruta decide (las públicas se leen sin cuenta)
oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


def exigir_secreto() -> str:
    """La API no arranca sin JWT_SECRET (lo llama el lifespan de main.py)."""
    if not config.JWT_SECRET:
        raise RuntimeError(
            "Falta JWT_SECRET en el .env: la API no puede firmar sesiones. Generarlo con "
            "python -c \"import secrets; print(secrets.token_hex(32))\" (ver .env.example)."
        )
    return config.JWT_SECRET


def hashear(contrasena: str) -> str:
    return bcrypt.hashpw(contrasena.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verificar(contrasena: str, hash_guardado: str) -> bool:
    try:
        return bcrypt.checkpw(contrasena.encode("utf-8"), hash_guardado.encode("ascii"))
    except ValueError:
        return False


def crear_token(usuario_id: int) -> str:
    ahora = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(usuario_id), "iat": ahora, "exp": ahora + DURACION},
                      exigir_secreto(), algorithm=ALGORITMO)


def usuario_desde_token(token: str) -> int:
    """ID de usuario de un token válido (lo usan el agente y MCP de F4 vía `herramientas.usuario_id_desde_token`).
    Lanza `jwt.PyJWTError`, `KeyError` o `ValueError` si el token no sirve."""
    return int(jwt.decode(token, exigir_secreto(), algorithms=[ALGORITMO])["sub"])


def _no_autenticado() -> HTTPException:
    return HTTPException(401, "Sesión inválida o vencida", headers={"WWW-Authenticate": "Bearer"})


def usuario_opcional(token: str | None = Depends(oauth2), db: Session = Depends(get_session)) -> Usuario | None:
    """Usuario del token, o None sin token. Un token presente pero inválido o vencido es 401 (no anónimo)."""
    if not token:
        return None
    try:
        datos = jwt.decode(token, exigir_secreto(), algorithms=[ALGORITMO])
        usuario = db.get(Usuario, int(datos["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError) as err:
        raise _no_autenticado() from err
    if usuario is None:                                  # cuenta borrada con un token aún vigente
        raise _no_autenticado()
    return usuario


def usuario_requerido(usuario: Usuario | None = Depends(usuario_opcional)) -> Usuario:
    if usuario is None:
        raise _no_autenticado()
    return usuario
