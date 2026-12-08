"""Usuarios, suplentes (RF-28 / DEC-07), catálogos y auditoría (RNF-S-02)."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..common import Texto, conflict, not_found, row
from ..db import get_db
from ..models import ROLES, Articulo, Auditoria, Maquina, Usuario
from ..security import audit, current_user, hash_password, require_roles

router = APIRouter(prefix="/api", tags=["Administración"])


class UsuarioIn(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern=r"^[a-z0-9._-]+$")
    alias: str = Field(min_length=2, max_length=60)
    rol: str
    password: str = Field(min_length=8, max_length=80)


class UsuarioUpd(BaseModel):
    activo: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=80)
    alias: str | None = Field(default=None, min_length=2, max_length=60)


class SuplenteIn(BaseModel):
    usuario_id: int
    desde: date
    hasta: date


class ArticuloIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9-]+$")
    descripcion: Texto
    tipo: Literal["MP", "PIGMENTO", "PELETIZADO", "PT", "SCRAP"]
    cuenta: str = Field(min_length=2, max_length=10)


class MaquinaIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9-]+$")
    descripcion: Texto
    etapa: Literal["PELETIZADO", "BOBINAS"]


def u_dict(u: Usuario) -> dict:
    return row(u, "id", "username", "alias", "rol", "activo", "suplente_mp", "suplente_desde", "suplente_hasta",
               rol_nombre=ROLES.get(u.rol, u.rol))


@router.get("/roles")
def roles(user: Usuario = Depends(current_user)):
    return [{"rol": k, "nombre": v} for k, v in ROLES.items()]


@router.get("/usuarios/responsables")
def responsables(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return [{"id": u.id, "alias": u.alias} for u in
            db.scalars(select(Usuario).where(Usuario.rol == "JEFATURA_PLANTA", Usuario.activo.is_(True)))]


@router.get("/usuarios")
def listar_usuarios(db: Session = Depends(get_db),
                    user: Usuario = Depends(require_roles("ADMIN", "GERENTE", accion="listar usuarios", entidad="usuario"))):
    return [u_dict(u) for u in db.scalars(select(Usuario).order_by(Usuario.rol, Usuario.username))]


@router.post("/usuarios", status_code=201)
def crear_usuario(data: UsuarioIn, db: Session = Depends(get_db),
                  user: Usuario = Depends(require_roles("ADMIN", accion="crear usuario", entidad="usuario"))):
    if data.rol not in ROLES:
        raise HTTPException(422, f"Rol inexistente: {data.rol}")
    if db.scalar(select(Usuario).where(Usuario.username == data.username)):
        conflict("Ese nombre de usuario ya existe.")
    u = Usuario(username=data.username, alias=data.alias, rol=data.rol, password_hash=hash_password(data.password))
    db.add(u)
    db.flush()
    audit(db, user, "crear usuario", "usuario", u.username, despues={"rol": u.rol, "alias": u.alias})
    db.commit()
    return u_dict(u)


@router.patch("/usuarios/{uid}")
def actualizar_usuario(uid: int, data: UsuarioUpd, db: Session = Depends(get_db),
                       user: Usuario = Depends(require_roles("ADMIN", accion="modificar usuario", entidad="usuario"))):
    u = db.get(Usuario, uid)
    if u is None:
        not_found("el usuario", uid)
    antes = u_dict(u)
    if data.activo is not None:
        u.activo = data.activo
    if data.alias:
        u.alias = data.alias
    if data.password:
        u.password_hash = hash_password(data.password)
    audit(db, user, "modificar usuario", "usuario", u.username, antes=antes,
          despues={**u_dict(u), "password_cambiada": bool(data.password)})
    db.commit()
    return u_dict(u)


# RF-28 / DEC-07 ------------------------------------------------------
@router.post("/suplentes")
def designar_suplente(data: SuplenteIn, db: Session = Depends(get_db),
                      user: Usuario = Depends(require_roles("GERENTE", accion="designar suplente", entidad="usuario"))):
    u = db.get(Usuario, data.usuario_id)
    if u is None or not u.activo:
        not_found("el usuario activo", data.usuario_id)
    if data.hasta < data.desde:
        raise HTTPException(422, "La fecha final es anterior a la inicial.")
    antes = u_dict(u)
    u.suplente_mp, u.suplente_desde, u.suplente_hasta = True, data.desde, data.hasta
    audit(db, user, "designar suplente de ingresos MP", "usuario", u.username, antes=antes, despues=u_dict(u))
    db.commit()
    return u_dict(u)


@router.delete("/suplentes/{uid}")
def revocar_suplente(uid: int, db: Session = Depends(get_db),
                     user: Usuario = Depends(require_roles("GERENTE", accion="revocar suplente", entidad="usuario"))):
    u = db.get(Usuario, uid)
    if u is None:
        not_found("el usuario", uid)
    antes = u_dict(u)
    u.suplente_mp, u.suplente_desde, u.suplente_hasta = False, None, None
    audit(db, user, "revocar suplente", "usuario", u.username, antes=antes, despues=u_dict(u))
    db.commit()
    return u_dict(u)


# Catálogos -----------------------------------------------------------
@router.get("/articulos")
def articulos(tipo: str | None = None, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    q = select(Articulo).order_by(Articulo.tipo, Articulo.codigo)
    if tipo:
        q = q.where(Articulo.tipo.in_(tipo.split(",")))
    return [row(a, "codigo", "descripcion", "tipo", "cuenta", "activo") for a in db.scalars(q)]


@router.post("/articulos", status_code=201)
def crear_articulo(data: ArticuloIn, db: Session = Depends(get_db),
                   user: Usuario = Depends(require_roles("ADMIN", accion="crear artículo", entidad="articulo"))):
    if db.get(Articulo, data.codigo):
        conflict("El código ya existe.")
    a = Articulo(**data.model_dump())
    db.add(a)
    audit(db, user, "crear artículo", "articulo", a.codigo, despues=data.model_dump())
    db.commit()
    return row(a, "codigo", "descripcion", "tipo", "cuenta", "activo")


@router.get("/maquinas")
def maquinas(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return [row(m, "codigo", "descripcion", "etapa") for m in db.scalars(select(Maquina).order_by(Maquina.codigo))]


@router.post("/maquinas", status_code=201)
def crear_maquina(data: MaquinaIn, db: Session = Depends(get_db),
                  user: Usuario = Depends(require_roles("ADMIN", accion="crear máquina", entidad="maquina"))):
    if db.get(Maquina, data.codigo):
        conflict("El código ya existe.")
    m = Maquina(**data.model_dump())
    db.add(m)
    audit(db, user, "crear máquina", "maquina", m.codigo, despues=data.model_dump())
    db.commit()
    return row(m, "codigo", "descripcion", "etapa")


# RNF-S-02 ------------------------------------------------------------
@router.get("/auditoria")
def auditoria(resultado: str | None = None, entidad: str | None = None, limite: int = 300,
              db: Session = Depends(get_db),
              user: Usuario = Depends(require_roles("ADMIN", "GERENTE", accion="consultar auditoría", entidad="auditoria"))):
    q = select(Auditoria).order_by(Auditoria.id.desc()).limit(min(limite, 2000))
    if resultado:
        q = q.where(Auditoria.resultado == resultado)
    if entidad:
        q = q.where(Auditoria.entidad == entidad)
    return [row(a, "id", "fecha", "usuario", "rol", "accion", "entidad", "entidad_id", "resultado",
                "valor_anterior", "valor_nuevo", "detalle") for a in db.scalars(q)]
