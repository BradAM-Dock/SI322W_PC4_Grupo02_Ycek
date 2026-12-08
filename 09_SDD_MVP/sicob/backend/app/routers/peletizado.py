"""Almacén intermedio de peletizado: RF-25."""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..common import KgPos, row
from ..db import get_db
from ..models import Articulo, MovimientoKardex, Usuario
from ..security import audit, current_user, require_roles
from ..services import articulo_valido, mover_kardex, saldo_kardex

router = APIRouter(prefix="/api/peletizado", tags=["Almacén de peletizado"])


class MovPeletIn(BaseModel):
    tipo: Literal["INGRESO", "SALIDA"]
    articulo: str
    kilos: KgPos
    parte: str = Field(min_length=1, max_length=30)
    origen: str = Field(min_length=1, max_length=80, description="Planta de peletizado, compra, extrusión…")
    lote: str | None = Field(default=None, max_length=30)


@router.get("/saldos")
def saldos(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return [{"articulo": a.codigo, "descripcion": a.descripcion, "saldo_kg": saldo_kardex(db, "PELETIZADO", a.codigo)}
            for a in db.scalars(select(Articulo).where(Articulo.tipo == "PELETIZADO").order_by(Articulo.codigo))]


@router.get("/movimientos")
def movimientos(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    q = select(MovimientoKardex).where(MovimientoKardex.almacen == "PELETIZADO").order_by(MovimientoKardex.id.desc())
    return [row(m, "id", "tipo", "articulo", "kilos", "lote", "referencia", "motivo", "creado_en")
            for m in db.scalars(q)]


@router.post("/movimientos", status_code=201)
def registrar(data: MovPeletIn, db: Session = Depends(get_db),
              user: Usuario = Depends(require_roles("ALMACEN_PELETIZADO", accion="registrar movimiento de peletizado",
                                                    entidad="kardex"))):
    art = articulo_valido(db, data.articulo, {"PELETIZADO"})
    m = mover_kardex(db, user, "PELETIZADO", art, data.tipo, data.kilos, referencia=f"Parte {data.parte}",
                     lote=data.lote, motivo=data.origen)
    audit(db, user, f"registrar {data.tipo.lower()} peletizado", "kardex", m.id, despues=data.model_dump())
    db.commit()
    return {**row(m, "id", "tipo", "articulo", "kilos", "lote", "referencia", "motivo", "creado_en"),
            "saldo_kg": saldo_kardex(db, "PELETIZADO", art.codigo)}
