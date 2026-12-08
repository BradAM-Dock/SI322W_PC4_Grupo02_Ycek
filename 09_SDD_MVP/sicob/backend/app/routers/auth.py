from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ROLES, Sesion, Usuario
from ..security import audit, crear_sesion, current_user, verify_password

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


class LoginIn(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(Usuario).where(Usuario.username == data.username.strip().lower()))
    if user is None or not user.activo or not verify_password(data.password, user.password_hash):
        audit(db, user, "iniciar sesión", "sesion", resultado="DENEGADO",
              detalle=f"usuario={data.username}", commit=True)
        raise HTTPException(401, "Usuario o contraseña incorrectos.")
    token = crear_sesion(db, user)
    audit(db, user, "iniciar sesión", "sesion", commit=True)
    return {"token": token, "usuario": perfil(user)}


@router.post("/logout")
def logout(authorization: str | None = Header(default=None), db: Session = Depends(get_db),
           user: Usuario = Depends(current_user)):
    token = authorization.split(" ", 1)[1].strip()
    ses = db.get(Sesion, token)
    if ses:
        db.delete(ses)
        db.commit()
    return {"ok": True}


@router.get("/me")
def me(user: Usuario = Depends(current_user)):
    return perfil(user)


def perfil(u: Usuario) -> dict:
    return {"id": u.id, "username": u.username, "alias": u.alias, "rol": u.rol,
            "rol_nombre": ROLES.get(u.rol, u.rol), "suplente_mp": u.suplente_mp,
            "suplente_desde": u.suplente_desde.isoformat() if u.suplente_desde else None,
            "suplente_hasta": u.suplente_hasta.isoformat() if u.suplente_hasta else None}
