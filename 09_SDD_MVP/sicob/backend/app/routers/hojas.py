"""Hoja de producción: RF-01, RF-02, RF-03, RF-04, RF-05, RF-24 (+ anulación, RNF-S-02)."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..common import KgNoNeg, KgPos, Texto, alias, conflict, not_found, row
from ..db import get_db
from ..models import (HOJA_EDITABLE, Consumo, HojaProduccion, Maquina, OrdenTrabajo, Produccion,
                      RecepcionAPT, Usuario)
from ..security import audit, current_user, deny, require_roles
from ..services import (articulo_valido, cierre_de_turno, evaluar_cierre, siguiente_codigo,
                        totales_hoja)

router = APIRouter(prefix="/api/hojas", tags=["Hoja de producción"])

PLANTA = ("OPERARIO", "JEFATURA_PLANTA")
Turno = Literal["DIA", "NOCHE"]


# ------------------------------------------------------------------ esquemas
class HojaIn(BaseModel):
    fecha: date
    lote: str = Field(min_length=1, max_length=30)
    turno: Turno | None = None
    maquina: str | None = None
    orden_id: int | None = None
    responsable_id: int | None = None
    saldo_inicial_kg: KgNoNeg = 0.0


class HojaUpd(BaseModel):
    turno: Turno | None = None
    maquina: str | None = None
    orden_id: int | None = None
    responsable_id: int | None = None
    saldo_inicial_kg: KgNoNeg | None = None


class ConsumoIn(BaseModel):
    articulo: str = Field(min_length=1, max_length=20)
    kilos: KgPos
    unidad: Literal["kg"]
    lote_mp: str | None = Field(default=None, max_length=30)


class ProduccionIn(BaseModel):
    producto: str = Field(min_length=1, max_length=20)
    unidad: Literal["kg"]
    pt_kg: KgNoNeg
    merma_kg: KgNoNeg = 0.0
    motivo_merma: str | None = Field(default=None, max_length=120)
    desperdicio_kg: KgNoNeg = 0.0
    evaporacion_kg: KgNoNeg = 0.0
    saldo_maquina_kg: KgNoNeg = 0.0


class AnularIn(BaseModel):
    motivo: Texto


# ------------------------------------------------------------------ serialización
def hoja_dict(h: HojaProduccion, detalle: bool = True) -> dict:
    d = row(h, "id", "codigo", "fecha", "turno", "maquina", "etapa", "orden_id", "lote",
            "saldo_inicial_kg", "estado", "faltantes", "cuadre_ok", "diferencia_kg",
            "tolerancia_aplicada", "cierre_turno", "firmado_en", "plazo", "motivo_anulacion",
            "consolidado_id", "responsable_id", "creado_en")
    d["orden"] = h.orden.codigo if h.orden else None
    d["responsable"] = alias(h.responsable)
    d["operario"] = alias(h.operario)
    d["firmante"] = alias(h.firmante)
    d["totales"] = totales_hoja(h)
    if detalle:
        d["consumos"] = [row(c, "id", "articulo", "kilos", "lote_mp", "registrado_en") for c in h.consumos]
        d["producciones"] = [row(p, "id", "producto", "pt_kg", "merma_kg", "motivo_merma",
                                 "desperdicio_kg", "evaporacion_kg", "saldo_maquina_kg",
                                 "registrado_en") for p in h.producciones]
    return d


def snapshot(h: HojaProduccion) -> dict:
    return {k: v for k, v in hoja_dict(h, detalle=True).items() if k not in ("totales",)}


def get_hoja(db: Session, hoja_id: int) -> HojaProduccion:
    h = db.get(HojaProduccion, hoja_id)
    if h is None:
        not_found("la hoja", hoja_id)
    return h


def exigir_editable(h: HojaProduccion):
    if h.estado not in HOJA_EDITABLE:
        conflict(f"La hoja {h.codigo} está {h.estado} y ya no se puede modificar.")


def tras_editar(h: HojaProduccion):
    # Toda modificación invalida el cierre previo: la hoja vuelve a BORRADOR.
    if h.estado in ("PENDIENTE_FIRMA", "NO_CUADRA", "INCOMPLETO"):
        h.estado, h.cuadre_ok = "BORRADOR", None


def aplicar_cabecera(db: Session, h: HojaProduccion, data: dict):
    if data.get("maquina") is not None:
        m = db.get(Maquina, data["maquina"])
        if m is None:
            raise HTTPException(422, f"Máquina no registrada: {data['maquina']} (campo «máquina»).")
        h.maquina, h.etapa = m.codigo, m.etapa
    if data.get("orden_id") is not None:
        o = db.get(OrdenTrabajo, data["orden_id"])
        if o is None:
            raise HTTPException(422, "Orden de trabajo inexistente (campo «orden de trabajo»).")
        if o.estado != "ABIERTA":
            conflict(f"La orden {o.codigo} está {o.estado}.")
        h.orden_id = o.id
    if data.get("responsable_id") is not None:
        r = db.get(Usuario, data["responsable_id"])
        if r is None or r.rol != "JEFATURA_PLANTA" or not r.activo:
            raise HTTPException(422, "El responsable debe ser un usuario activo de Jefatura de Planta.")
        h.responsable_id = r.id
    if data.get("turno") is not None:
        h.turno = data["turno"]
    if data.get("saldo_inicial_kg") is not None:
        h.saldo_inicial_kg = data["saldo_inicial_kg"]
    if h.turno:
        h.cierre_turno = cierre_de_turno(db, h.fecha, h.turno)


# ------------------------------------------------------------------ endpoints
@router.get("")
def listar(estado: str | None = None, etapa: str | None = None, turno: str | None = None,
           desde: date | None = None, hasta: date | None = None, db: Session = Depends(get_db),
           user: Usuario = Depends(current_user)):
    q = select(HojaProduccion).order_by(HojaProduccion.fecha.desc(), HojaProduccion.id.desc())
    if estado:
        q = q.where(HojaProduccion.estado == estado)
    if etapa:
        q = q.where(HojaProduccion.etapa == etapa)
    if turno:
        q = q.where(HojaProduccion.turno == turno)
    if desde:
        q = q.where(HojaProduccion.fecha >= desde)
    if hasta:
        q = q.where(HojaProduccion.fecha <= hasta)
    return [hoja_dict(h, detalle=False) for h in db.scalars(q)]


@router.post("", status_code=201)
def crear(data: HojaIn, db: Session = Depends(get_db),
          user: Usuario = Depends(require_roles(*PLANTA, accion="crear hoja de producción", entidad="hoja"))):
    h = HojaProduccion(codigo=siguiente_codigo(db, HojaProduccion, "HP"), fecha=data.fecha,
                       lote=data.lote.strip(), operario_id=user.id, estado="BORRADOR",
                       creado_en=clock.now())
    db.add(h)
    aplicar_cabecera(db, h, data.model_dump())
    db.flush()
    audit(db, user, "crear hoja", "hoja", h.codigo, despues=snapshot(h))
    db.commit()
    return hoja_dict(h)


@router.get("/{hoja_id}")
def ver(hoja_id: int, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return hoja_dict(get_hoja(db, hoja_id))


@router.patch("/{hoja_id}")
def actualizar(hoja_id: int, data: HojaUpd, db: Session = Depends(get_db),
               user: Usuario = Depends(require_roles(*PLANTA, accion="modificar hoja", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    exigir_editable(h)
    antes = snapshot(h)
    aplicar_cabecera(db, h, data.model_dump(exclude_unset=True))
    tras_editar(h)
    audit(db, user, "modificar cabecera", "hoja", h.codigo, antes=antes, despues=snapshot(h))
    db.commit()
    return hoja_dict(h)


# RF-01 ---------------------------------------------------------------
@router.post("/{hoja_id}/consumos", status_code=201)
def agregar_consumo(hoja_id: int, data: ConsumoIn, db: Session = Depends(get_db),
                    user: Usuario = Depends(require_roles(*PLANTA, accion="registrar consumo", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    exigir_editable(h)
    articulo_valido(db, data.articulo, {"MP", "PIGMENTO", "PELETIZADO", "SCRAP"})
    c = Consumo(hoja_id=h.id, articulo=data.articulo, kilos=data.kilos, lote_mp=data.lote_mp,
                registrado_por=user.id, registrado_en=clock.now())
    db.add(c)
    tras_editar(h)
    db.flush()
    audit(db, user, "registrar consumo", "hoja", h.codigo, despues=data.model_dump())
    db.commit()
    db.refresh(h)
    return hoja_dict(h)


@router.put("/{hoja_id}/consumos/{cid}")
def editar_consumo(hoja_id: int, cid: int, data: ConsumoIn, db: Session = Depends(get_db),
                   user: Usuario = Depends(require_roles(*PLANTA, accion="corregir consumo", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    exigir_editable(h)
    c = db.get(Consumo, cid)
    if c is None or c.hoja_id != h.id:
        not_found("el consumo", cid)
    articulo_valido(db, data.articulo, {"MP", "PIGMENTO", "PELETIZADO", "SCRAP"})
    antes = row(c, "articulo", "kilos", "lote_mp")
    c.articulo, c.kilos, c.lote_mp = data.articulo, data.kilos, data.lote_mp
    tras_editar(h)
    audit(db, user, "corregir consumo", "hoja", h.codigo, antes=antes, despues=data.model_dump())
    db.commit()
    db.refresh(h)
    return hoja_dict(h)


@router.delete("/{hoja_id}/consumos/{cid}")
def borrar_consumo(hoja_id: int, cid: int, db: Session = Depends(get_db),
                   user: Usuario = Depends(require_roles(*PLANTA, accion="eliminar consumo", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    exigir_editable(h)
    c = db.get(Consumo, cid)
    if c is None or c.hoja_id != h.id:
        not_found("el consumo", cid)
    antes = row(c, "articulo", "kilos", "lote_mp")
    h.consumos.remove(c)
    tras_editar(h)
    audit(db, user, "eliminar consumo", "hoja", h.codigo, antes=antes)
    db.commit()
    db.refresh(h)
    return hoja_dict(h)


# RF-02 ---------------------------------------------------------------
def validar_produccion(db: Session, h: HojaProduccion, data: ProduccionIn):
    tipos = {"PT"} if h.etapa == "BOBINAS" else {"PELETIZADO"} if h.etapa == "PELETIZADO" else {"PT", "PELETIZADO"}
    articulo_valido(db, data.producto, tipos, campo="producto")
    if data.merma_kg > 0 and not (data.motivo_merma or "").strip():
        raise HTTPException(422, "Indique el motivo de la merma (campo «motivo_merma»).")


@router.post("/{hoja_id}/producciones", status_code=201)
def agregar_produccion(hoja_id: int, data: ProduccionIn, db: Session = Depends(get_db),
                       user: Usuario = Depends(require_roles(*PLANTA, accion="registrar producción", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    exigir_editable(h)
    validar_produccion(db, h, data)
    p = Produccion(hoja_id=h.id, registrado_por=user.id, registrado_en=clock.now(),
                   **data.model_dump(exclude={"unidad"}))
    db.add(p)
    tras_editar(h)
    db.flush()
    audit(db, user, "registrar producción", "hoja", h.codigo, despues=data.model_dump())
    db.commit()
    db.refresh(h)
    return hoja_dict(h)


@router.put("/{hoja_id}/producciones/{pid}")
def editar_produccion(hoja_id: int, pid: int, data: ProduccionIn, db: Session = Depends(get_db),
                      user: Usuario = Depends(require_roles(*PLANTA, accion="corregir producción", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    exigir_editable(h)
    p = db.get(Produccion, pid)
    if p is None or p.hoja_id != h.id:
        not_found("la producción", pid)
    validar_produccion(db, h, data)
    antes = row(p, "producto", "pt_kg", "merma_kg", "motivo_merma", "desperdicio_kg",
                "evaporacion_kg", "saldo_maquina_kg")
    for k, v in data.model_dump(exclude={"unidad"}).items():
        setattr(p, k, v)
    tras_editar(h)
    audit(db, user, "corregir producción", "hoja", h.codigo, antes=antes, despues=data.model_dump())
    db.commit()
    db.refresh(h)
    return hoja_dict(h)


@router.delete("/{hoja_id}/producciones/{pid}")
def borrar_produccion(hoja_id: int, pid: int, db: Session = Depends(get_db),
                      user: Usuario = Depends(require_roles(*PLANTA, accion="eliminar producción", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    exigir_editable(h)
    p = db.get(Produccion, pid)
    if p is None or p.hoja_id != h.id:
        not_found("la producción", pid)
    antes = row(p, "producto", "pt_kg", "merma_kg", "desperdicio_kg")
    h.producciones.remove(p)
    tras_editar(h)
    audit(db, user, "eliminar producción", "hoja", h.codigo, antes=antes)
    db.commit()
    db.refresh(h)
    return hoja_dict(h)


# RF-03 + RF-24 -------------------------------------------------------
@router.post("/{hoja_id}/cerrar")
def cerrar(hoja_id: int, db: Session = Depends(get_db),
           user: Usuario = Depends(require_roles(*PLANTA, accion="cerrar hoja", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    exigir_editable(h)
    antes = h.estado
    resultado = evaluar_cierre(db, h)
    audit(db, user, "cerrar hoja", "hoja", h.codigo, antes={"estado": antes},
          despues={k: v for k, v in resultado.items()})
    db.commit()
    return {"hoja": hoja_dict(h), "resultado": resultado}


# RF-04 + RF-05 -------------------------------------------------------
@router.post("/{hoja_id}/firmar")
def firmar(hoja_id: int, db: Session = Depends(get_db),
           user: Usuario = Depends(require_roles("JEFATURA_PLANTA", accion="firmar V°B° de hoja", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    if h.responsable_id != user.id:
        deny(db, user, "firmar V°B° de hoja", "hoja", h.codigo,
             detalle="El firmante no es el responsable asignado a la hoja.")
    if h.estado != "PENDIENTE_FIRMA":
        conflict(f"Solo se firma una hoja completa y cuadrada (PENDIENTE_FIRMA); la hoja está {h.estado}.")
    from ..services import clasificar_plazo
    ahora = clock.now()
    antes = h.estado
    h.estado, h.firmado_por, h.firmado_en = "COMPLETO_FIRMADO", user.id, ahora
    h.plazo = clasificar_plazo(db, h, ahora)
    # Las bobinas recibidas antes de la firma quedan listas para confirmar (RF-07 → RF-08).
    for r in db.scalars(select(RecepcionAPT).where(RecepcionAPT.hoja_id == h.id,
                                                   RecepcionAPT.estado == "RECIBIDO_PENDIENTE_DE_PARTE")):
        r.estado = "RECIBIDO"
    audit(db, user, "firmar V°B°", "hoja", h.codigo, antes={"estado": antes},
          despues={"estado": h.estado, "firmado_en": ahora, "plazo": h.plazo})
    db.commit()
    return hoja_dict(h)


@router.post("/{hoja_id}/anular")
def anular(hoja_id: int, data: AnularIn, db: Session = Depends(get_db),
           user: Usuario = Depends(require_roles("JEFATURA_PLANTA", accion="anular hoja", entidad="hoja"))):
    h = get_hoja(db, hoja_id)
    if h.estado in ("CONSOLIDADO", "ANULADO"):
        conflict(f"La hoja está {h.estado}; no se puede anular.")
    confirmada = db.scalar(select(RecepcionAPT).where(RecepcionAPT.hoja_id == h.id,
                                                      RecepcionAPT.estado == "DISPONIBLE"))
    if confirmada:
        conflict("La hoja ya tiene un ingreso confirmado al APT; corrija primero el Kardex.")
    antes = h.estado
    h.estado, h.motivo_anulacion = "ANULADO", data.motivo
    audit(db, user, "anular hoja", "hoja", h.codigo, antes={"estado": antes},
          despues={"estado": "ANULADO", "motivo": data.motivo})
    db.commit()
    return hoja_dict(h)
