"""Calibración, conformidad y reciclaje interno: RF-16, RF-17, RF-26."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..common import kg, KgPos, Texto, alias, conflict, not_found, row
from ..db import get_db
from ..models import (Articulo, Calibracion, LoteMP, Maquina, MovimientoMP, NoConforme, OrdenTrabajo,
                      RecepcionAPT, Reingreso, Usuario)
from ..security import audit, current_user, require_roles
from ..services import articulo_valido, mover_kardex, saldo_kardex

router = APIRouter(prefix="/api/calidad", tags=["Calidad y reciclaje"])
JEFE = ("JEFE_PLANTA",)
SCRAP_INTERNO = "SCR-INT"


class CalibracionIn(BaseModel):
    orden_id: int
    maquina: str
    lote: str = Field(min_length=1, max_length=30)
    medida_anterior: str | None = Field(default=None, max_length=30)
    medida_calibrada: str = Field(min_length=1, max_length=30)
    kilos_prueba: KgPos
    resultado: Literal["CONFORME", "NO_CONFORME"]


class NoConformeIn(BaseModel):
    lote: str = Field(min_length=1, max_length=30)
    orden_id: int | None = None
    producto: str
    kilos: KgPos
    motivo: Texto


class ReingresoIn(BaseModel):
    origen: Literal["CALIBRACION", "NO_CONFORME"]
    origen_id: int | None = None
    orden_id: int | None = None
    lote_origen: str | None = Field(default=None, max_length=30)
    kilos: KgPos


def orden_valida(db: Session, oid: int | None) -> OrdenTrabajo:
    o = db.get(OrdenTrabajo, oid) if oid is not None else None
    if o is None:
        raise HTTPException(422, "Indique una orden de trabajo existente (campo «orden_id»).")
    return o


# RF-16 ---------------------------------------------------------------
@router.get("/calibraciones")
def listar_calibraciones(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return [row(c, "id", "orden_id", "maquina", "lote", "medida_anterior", "medida_calibrada", "kilos_prueba",
                "resultado", "vb_en", "reingresada", orden=db.get(OrdenTrabajo, c.orden_id).codigo,
                vb_por=alias(db.get(Usuario, c.vb_por)))
            for c in db.scalars(select(Calibracion).order_by(Calibracion.id.desc()))]


@router.post("/calibraciones", status_code=201)
def registrar_calibracion(data: CalibracionIn, db: Session = Depends(get_db),
                          user: Usuario = Depends(require_roles(*JEFE, accion="registrar calibración y V°B°",
                                                                entidad="calibracion"))):
    o = orden_valida(db, data.orden_id)
    if db.get(Maquina, data.maquina) is None:
        raise HTTPException(422, f"Máquina no registrada: {data.maquina}.")
    c = Calibracion(vb_por=user.id, vb_en=clock.now(), **data.model_dump())
    db.add(c)
    db.flush()
    audit(db, user, "registrar calibración (V°B°)", "calibracion", c.id, despues=data.model_dump())
    db.commit()
    return row(c, "id", "orden_id", "maquina", "lote", "medida_calibrada", "kilos_prueba", "resultado", "vb_en",
               orden=o.codigo, vb_por=user.alias)


# RF-17 ---------------------------------------------------------------
@router.get("/no-conformes")
def listar_nc(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return [row(n, "id", "lote", "orden_id", "producto", "kilos", "motivo", "en_apt", "estado", "registrado_en",
                registrado_por=alias(db.get(Usuario, n.registrado_por)))
            for n in db.scalars(select(NoConforme).order_by(NoConforme.id.desc()))]


@router.post("/no-conformes", status_code=201)
def registrar_nc(data: NoConformeIn, db: Session = Depends(get_db),
                 user: Usuario = Depends(require_roles(*JEFE, accion="declarar producto no conforme",
                                                       entidad="no_conforme"))):
    art = articulo_valido(db, data.producto, {"PT", "PELETIZADO"}, campo="producto")
    if data.orden_id is not None:
        orden_valida(db, data.orden_id)
    # Si el lote ya ingresó al APT, sus kilos salen del disponible para venta.
    en_apt = db.scalar(select(RecepcionAPT).where(RecepcionAPT.lote == data.lote,
                                                  RecepcionAPT.estado == "DISPONIBLE")) is not None
    n = NoConforme(registrado_por=user.id, registrado_en=clock.now(), en_apt=en_apt, **data.model_dump())
    db.add(n)
    db.flush()
    if en_apt:
        disponible_lote = saldo_kardex(db, "APT", art.codigo, data.lote)
        if data.kilos > disponible_lote + 1e-9:
            conflict(f"El lote {data.lote} tiene {kg(disponible_lote, 2)} kg disponibles en el APT.")
        mover_kardex(db, user, "APT", art, "SALIDA", data.kilos, referencia=f"No conforme #{n.id}",
                     lote=data.lote, motivo="Excluido del disponible: no conforme")
    audit(db, user, "declarar no conforme", "no_conforme", n.id, despues={**data.model_dump(), "en_apt": en_apt})
    db.commit()
    return row(n, "id", "lote", "producto", "kilos", "motivo", "en_apt", "estado", "registrado_en")


# RF-26 ---------------------------------------------------------------
@router.get("/reingresos")
def listar_reingresos(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return [row(r, "id", "origen", "origen_id", "orden_id", "lote_origen", "kilos", "movimiento_mp_id",
                "registrado_en", orden=db.get(OrdenTrabajo, r.orden_id).codigo)
            for r in db.scalars(select(Reingreso).order_by(Reingreso.id.desc()))]


@router.post("/reingresos", status_code=201)
def registrar_reingreso(data: ReingresoIn, db: Session = Depends(get_db),
                        user: Usuario = Depends(require_roles(*JEFE, accion="registrar reingreso a reciclaje",
                                                              entidad="reingreso"))):
    o = orden_valida(db, data.orden_id)
    if not data.lote_origen:
        raise HTTPException(422, "Indique el lote de origen (campo «lote_origen»).")
    origen_obj = None
    if data.origen_id is not None:
        model = Calibracion if data.origen == "CALIBRACION" else NoConforme
        origen_obj = db.get(model, data.origen_id)
        if origen_obj is None:
            not_found("el registro de origen", data.origen_id)
        if isinstance(origen_obj, NoConforme) and origen_obj.estado == "REINGRESADO":
            conflict("Ese producto no conforme ya fue reingresado.")
        if isinstance(origen_obj, Calibracion) and origen_obj.reingresada:
            conflict("Esa prueba de calibración ya fue reingresada.")
    scrap = db.get(Articulo, SCRAP_INTERNO)
    lote_codigo = f"SI-{data.lote_origen}"
    if db.get(LoteMP, lote_codigo) is None:
        db.add(LoteMP(codigo=lote_codigo, articulo=SCRAP_INTERNO, creado_en=clock.now()))
    m = MovimientoMP(tipo="INGRESO", articulo=SCRAP_INTERNO, guia=None, parte=f"REC-{o.codigo}",
                     peso_kg=data.kilos, lote=lote_codigo,
                     motivo=f"Reingreso a reciclaje interno ({data.origen.lower()}) — orden {o.codigo}",
                     fecha_recepcion=clock.now().date(), registrado_por=user.id, registrado_en=clock.now(),
                     orden_id=o.id)
    db.add(m)
    db.flush()
    mover_kardex(db, user, "MP", scrap, "INGRESO", data.kilos, referencia=f"Reingreso {o.codigo}",
                 lote=lote_codigo, motivo="Scrap interno (R10)")
    r = Reingreso(origen=data.origen, origen_id=data.origen_id, orden_id=o.id, lote_origen=data.lote_origen,
                  kilos=data.kilos, movimiento_mp_id=m.id, registrado_por=user.id, registrado_en=clock.now())
    db.add(r)
    if isinstance(origen_obj, NoConforme):
        origen_obj.estado = "REINGRESADO"
    if isinstance(origen_obj, Calibracion):
        origen_obj.reingresada = True
    db.flush()
    audit(db, user, "registrar reingreso", "reingreso", r.id, despues=data.model_dump())
    db.commit()
    return row(r, "id", "origen", "origen_id", "orden_id", "lote_origen", "kilos", "movimiento_mp_id",
               "registrado_en", orden=o.codigo, lote_scrap=lote_codigo)
