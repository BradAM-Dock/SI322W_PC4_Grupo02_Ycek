"""Autenticación y control de acceso por rol (RNF-S-01) con auditoría de denegaciones."""
import hashlib
import hmac
import json
import secrets
from datetime import timedelta

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from . import clock, config
from .db import get_db
from .models import Auditoria, Sesion, Usuario

_ITER = 200_000


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _ITER)
    return f"pbkdf2_sha256${_ITER}${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, it, salt, digest = stored.split("$")
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(it))
    return hmac.compare_digest(dk.hex(), digest)


def crear_sesion(db: Session, user: Usuario) -> str:
    token = secrets.token_urlsafe(32)
    ahora = clock.now()
    db.add(Sesion(token=token, usuario_id=user.id, creado_en=ahora,
                  expira_en=ahora + timedelta(hours=config.SESSION_HOURS)))
    db.commit()
    return token


def audit(db: Session, user: Usuario | None, accion: str, entidad: str, entidad_id=None,
          resultado: str = "OK", antes=None, despues=None, detalle: str | None = None,
          commit: bool = False):
    """Registra una entrada de auditoría (RNF-S-02)."""
    def dump(v):
        if v is None:
            return None
        return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)

    db.add(Auditoria(
        fecha=clock.now(), usuario=user.username if user else "anónimo",
        rol=user.rol if user else "-", accion=accion, entidad=entidad,
        entidad_id=None if entidad_id is None else str(entidad_id), resultado=resultado,
        valor_anterior=dump(antes), valor_nuevo=dump(despues), detalle=detalle))
    if commit:
        db.commit()


def current_user(authorization: str | None = Header(default=None),
                 db: Session = Depends(get_db)) -> Usuario:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sesión no iniciada.")
    token = authorization.split(" ", 1)[1].strip()
    ses = db.get(Sesion, token)
    if ses is None or ses.expira_en < clock.now() or not ses.usuario.activo:
        raise HTTPException(401, "Sesión vencida o inválida. Inicie sesión de nuevo.")
    return ses.usuario


def deny(db: Session, user: Usuario, accion: str, entidad: str, entidad_id=None, detalle=None):
    """Deniega, deja el intento registrado y corta la petición (RNF-S-01)."""
    audit(db, user, accion, entidad, entidad_id, resultado="DENEGADO", detalle=detalle, commit=True)
    raise HTTPException(403, f"Su rol ({user.rol}) no está autorizado para: {accion}.")


def require_roles(*roles: str, accion: str = "acción", entidad: str = "-"):
    def dep(user: Usuario = Depends(current_user), db: Session = Depends(get_db)) -> Usuario:
        if user.rol not in roles:
            deny(db, user, accion, entidad)
        return user
    return dep
