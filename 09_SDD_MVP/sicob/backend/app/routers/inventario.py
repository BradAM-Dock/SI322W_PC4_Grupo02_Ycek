"""Almacén de producto terminado y Kardex: RF-07, RF-08, RF-11 (+ consulta de Kardex)."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..common import KgNoNeg, KgPos, alias, conflict, not_found, row
from ..db import get_db
from ..models import (Articulo, ConteoFisico, HojaProduccion, MovimientoKardex, RecepcionAPT,
                      Usuario)
from ..security import audit, current_user, deny, require_roles
from ..services import articulo_valido, mover_kardex, saldo_kardex, totales_hoja

router = APIRouter(prefix="/api", tags=["Almacén e inventario"])


class RecepcionIn(BaseModel):
    hoja_id: int
    kilos_recibidos: KgPos
    producto: str | None = Field(default=None, max_length=20)


class ConfirmarIn(BaseModel):
    kilos_verificados: KgPos


class ConteoIn(BaseModel):
    almacen: Literal["APT", "MP", "PELETIZADO"]
    articulo: str
    conteo_kg: KgNoNeg


def rec_dict(r: RecepcionAPT, db: Session) -> dict:
    d = row(r, "id", "hoja_id", "lote", "producto", "kilos_recibidos", "kilos_verificados",
            "diferencia_kg", "estado", "recibido_en", "confirmado_en")
    d["hoja"] = r.hoja.codigo
    d["estado_hoja"] = r.hoja.estado
    d["pt_hoja_kg"] = totales_hoja(r.hoja)["pt_kg"]
    d["recibido_por"] = alias(db.get(Usuario, r.recibido_por))
    return d


# RF-07 ---------------------------------------------------------------
@router.get("/apt/recepciones")
def listar_recepciones(estado: str | None = None, db: Session = Depends(get_db),
                       user: Usuario = Depends(current_user)):
    q = select(RecepcionAPT).order_by(RecepcionAPT.id.desc())
    if estado:
        q = q.where(RecepcionAPT.estado == estado)
    return [rec_dict(r, db) for r in db.scalars(q)]


@router.post("/apt/recepciones", status_code=201)
def registrar_recepcion(data: RecepcionIn, db: Session = Depends(get_db),
                        user: Usuario = Depends(require_roles("ALMACEN", accion="registrar recepción en APT",
                                                              entidad="recepcion_apt"))):
    h = db.get(HojaProduccion, data.hoja_id)
    if h is None:
        not_found("la hoja", data.hoja_id)
    if h.estado == "ANULADO":
        conflict("La hoja está anulada.")
    if h.etapa != "BOBINAS":
        conflict("El APT recibe bobinas; la hoja no es de la etapa BOBINAS.")
    if db.scalar(select(RecepcionAPT).where(RecepcionAPT.hoja_id == h.id)):
        conflict(f"La hoja {h.codigo} ya tiene una recepción registrada.")
    producto = data.producto or (h.producciones[0].producto if h.producciones else None)
    if not producto:
        raise HTTPException(422, "Indique el producto recibido (campo «producto»).")
    articulo_valido(db, producto, {"PT"}, campo="producto")
    firmada = h.estado in ("COMPLETO_FIRMADO", "CONSOLIDADO")
    r = RecepcionAPT(hoja_id=h.id, lote=h.lote, producto=producto, kilos_recibidos=data.kilos_recibidos,
                     estado="RECIBIDO" if firmada else "RECIBIDO_PENDIENTE_DE_PARTE",
                     recibido_por=user.id, recibido_en=clock.now())
    db.add(r)
    db.flush()
    audit(db, user, "registrar recepción", "recepcion_apt", r.id,
          despues={"hoja": h.codigo, "kilos": data.kilos_recibidos, "estado": r.estado})
    db.commit()
    return rec_dict(r, db)


# RF-08 ---------------------------------------------------------------
@router.post("/apt/recepciones/{rid}/confirmar")
def confirmar_ingreso(rid: int, data: ConfirmarIn, db: Session = Depends(get_db),
                      user: Usuario = Depends(require_roles("ALMACEN", accion="confirmar ingreso al APT",
                                                            entidad="recepcion_apt"))):
    r = db.get(RecepcionAPT, rid)
    if r is None:
        not_found("la recepción", rid)
    if r.estado == "DISPONIBLE":
        conflict("El ingreso ya fue confirmado.")
    if r.hoja.estado not in ("COMPLETO_FIRMADO", "CONSOLIDADO"):
        conflict(f"No se puede confirmar: la hoja {r.hoja.codigo} no tiene V°B° (está {r.hoja.estado}).")
    art = db.get(Articulo, r.producto)
    pt_hoja = totales_hoja(r.hoja)["pt_kg"]
    r.kilos_verificados = data.kilos_verificados
    r.diferencia_kg = round(data.kilos_verificados - pt_hoja, 3)
    r.estado, r.confirmado_por, r.confirmado_en = "DISPONIBLE", user.id, clock.now()
    mover_kardex(db, user, "APT", art, "INGRESO", data.kilos_verificados,
                 referencia=f"Hoja {r.hoja.codigo}", lote=r.lote, motivo="Ingreso de producción")
    audit(db, user, "confirmar ingreso APT", "recepcion_apt", r.id,
          antes={"estado": "RECIBIDO"},
          despues={"kilos_verificados": data.kilos_verificados, "diferencia_kg": r.diferencia_kg})
    db.commit()
    return rec_dict(r, db)


# Kardex --------------------------------------------------------------
@router.get("/kardex")
def movimientos(almacen: str = "APT", articulo: str | None = None, db: Session = Depends(get_db),
                user: Usuario = Depends(current_user)):
    q = select(MovimientoKardex).where(MovimientoKardex.almacen == almacen).order_by(MovimientoKardex.id)
    if articulo:
        q = q.where(MovimientoKardex.articulo == articulo)
    saldo, out = {}, []
    for m in db.scalars(q):
        saldo[m.articulo] = saldo.get(m.articulo, 0.0) + (m.kilos if m.tipo == "INGRESO" else -m.kilos)
        out.append(row(m, "id", "articulo", "tipo", "kilos", "lote", "cuenta", "referencia", "motivo",
                       "creado_en", saldo_kg=round(saldo[m.articulo], 3)))
    return list(reversed(out))


@router.get("/kardex/saldos")
def saldos(almacen: str = "APT", db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    arts = db.scalars(select(Articulo).order_by(Articulo.codigo))
    res = []
    for a in arts:
        s = saldo_kardex(db, almacen, a.codigo)
        hay = db.scalar(select(MovimientoKardex.id).where(MovimientoKardex.almacen == almacen,
                                                          MovimientoKardex.articulo == a.codigo).limit(1))
        if hay:
            res.append({"articulo": a.codigo, "descripcion": a.descripcion, "tipo": a.tipo,
                        "cuenta": a.cuenta, "saldo_kg": s})
    return res


# RF-11 ---------------------------------------------------------------
@router.get("/inventario/conteos")
def listar_conteos(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return [row(c, "id", "almacen", "articulo", "conteo_kg", "saldo_kardex_kg", "diferencia_kg", "fecha",
                responsable=alias(db.get(Usuario, c.responsable_id)))
            for c in db.scalars(select(ConteoFisico).order_by(ConteoFisico.id.desc()))]


@router.post("/inventario/conteos", status_code=201)
def registrar_conteo(data: ConteoIn, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    permitido = {"APT": "ALMACEN", "MP": "ALMACEN", "PELETIZADO": "ALMACEN_PELETIZADO"}[data.almacen]
    if user.rol != permitido:
        deny(db, user, "registrar conteo físico", "conteo", detalle=f"almacén {data.almacen}")
    articulo_valido(db, data.articulo)
    saldo = saldo_kardex(db, data.almacen, data.articulo)
    c = ConteoFisico(almacen=data.almacen, articulo=data.articulo, conteo_kg=data.conteo_kg,
                     saldo_kardex_kg=saldo, diferencia_kg=round(data.conteo_kg - saldo, 3),
                     responsable_id=user.id, fecha=clock.now())
    db.add(c)
    db.flush()
    audit(db, user, "registrar conteo", "conteo", c.id, despues=row(c, "almacen", "articulo", "conteo_kg",
                                                                     "saldo_kardex_kg", "diferencia_kg"))
    db.commit()
    return row(c, "id", "almacen", "articulo", "conteo_kg", "saldo_kardex_kg", "diferencia_kg", "fecha",
               responsable=user.alias)
