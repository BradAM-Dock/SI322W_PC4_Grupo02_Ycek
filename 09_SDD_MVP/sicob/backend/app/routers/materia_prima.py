"""Materia prima: RF-09, RF-10, RF-15, RF-27, RF-28 y decisión de Compras (IF-08)."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..common import kg, KgNoNeg, KgPos, Texto, alias, conflict, not_found, row
from ..db import get_db
from ..models import (Aviso, Consumo, HojaProduccion, LoteMP, MovimientoMP, OrdenTrabajo, PedidoMP,
                      Usuario)
from ..security import audit, current_user, deny, require_roles
from ..services import articulo_valido, mover_kardex, saldo_kardex, siguiente_codigo

router = APIRouter(prefix="/api", tags=["Materia prima"])
TIPOS_MP = {"MP", "PIGMENTO", "PELETIZADO", "SCRAP"}


class PedidoMPIn(BaseModel):
    proveedor: Texto
    articulo: str
    cantidad_kg: KgPos
    origen: Literal["NACIONAL", "IMPORTADO"]


class IngresoIn(BaseModel):
    articulo: str
    pedido_mp_id: int | None = None
    guia: str = Field(min_length=1, max_length=30)
    parte: str = Field(min_length=1, max_length=30)
    peso_kg: KgPos
    lote: str = Field(min_length=1, max_length=30)
    motivo: str = Field(min_length=1, max_length=120)
    fecha_recepcion: date


class SalidaIn(BaseModel):
    articulo: str
    peso_kg: KgPos
    lote: str = Field(min_length=1, max_length=30)
    parte: str = Field(min_length=1, max_length=30)
    motivo: str = Field(min_length=1, max_length=120)
    orden_id: int | None = None


class LoteImportadoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=30)
    pedido_mp_id: int
    cubiculo: str = Field(min_length=1, max_length=20)
    guia: str = Field(min_length=1, max_length=30)
    bruto_kg: KgPos
    impurezas_kg: KgNoNeg
    esperado_kg: KgPos | None = None
    fecha_recepcion: date


class DecisionIn(BaseModel):
    decision: Literal["REPOSICION", "NOTA_CREDITO", "ACEPTAR_DIFERENCIA"]
    nota: str | None = Field(default=None, max_length=200)


# ------------------------------------------------------------------ RF-28: suplente
def suplente_vigente(u: Usuario, hoy: date) -> bool:
    return bool(u.suplente_mp and u.suplente_desde and u.suplente_hasta
                and u.suplente_desde <= hoy <= u.suplente_hasta)


def autorizar_ingreso(db: Session, user: Usuario, accion: str) -> bool:
    """Devuelve True si registra como suplente. Deniega y registra el intento si no procede."""
    if user.rol == "ALMACEN":
        return False
    if suplente_vigente(user, clock.now().date()):
        return True
    deny(db, user, accion, "movimiento_mp", detalle="Usuario sin rol de Almacén ni designación vigente de suplente")


def mov_dict(m: MovimientoMP, db: Session) -> dict:
    return row(m, "id", "tipo", "articulo", "pedido_mp_id", "guia", "parte", "peso_kg", "lote", "motivo",
               "fecha_recepcion", "registrado_en", "por_suplente", "orden_id",
               registrado_por=alias(db.get(Usuario, m.registrado_por)))


def lote_dict(l: LoteMP) -> dict:
    return row(l, "codigo", "articulo", "pedido_mp_id", "importado", "cubiculo", "bruto_kg", "impurezas_kg",
               "neto_kg", "esperado_kg", "diferencia_kg", "estado", "decision_compras", "nota_compras",
               "cerrado_en", "creado_en")


# ------------------------------------------------------------------ pedidos de MP
@router.get("/mp/pedidos")
def listar_pedidos_mp(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    out = []
    for p in db.scalars(select(PedidoMP).order_by(PedidoMP.id.desc())):
        out.append({**row(p, "id", "codigo", "proveedor", "articulo", "cantidad_kg", "origen", "creado_en"),
                    **estado_guias(db, p)})
    return out


@router.post("/mp/pedidos", status_code=201)
def crear_pedido_mp(data: PedidoMPIn, db: Session = Depends(get_db),
                    user: Usuario = Depends(require_roles("COMPRAS", accion="registrar pedido de MP",
                                                          entidad="pedido_mp"))):
    articulo_valido(db, data.articulo, TIPOS_MP)
    p = PedidoMP(codigo=siguiente_codigo(db, PedidoMP, "PMP"), creado_en=clock.now(), **data.model_dump())
    db.add(p)
    db.flush()
    audit(db, user, "registrar pedido MP", "pedido_mp", p.codigo, despues=data.model_dump())
    db.commit()
    return row(p, "id", "codigo", "proveedor", "articulo", "cantidad_kg", "origen")


# RF-15 ---------------------------------------------------------------
def estado_guias(db: Session, p: PedidoMP) -> dict:
    movs = list(db.scalars(select(MovimientoMP).where(MovimientoMP.pedido_mp_id == p.id,
                                                      MovimientoMP.tipo == "INGRESO")))
    acumulado = round(sum(m.peso_kg for m in movs), 3)
    pendiente = round(max(p.cantidad_kg - acumulado, 0.0), 3)
    return {"guias": [{"guia": m.guia, "fecha_recepcion": m.fecha_recepcion.isoformat() if m.fecha_recepcion else None,
                       "registrado_en": m.registrado_en.isoformat(sep=" ", timespec="minutes"),
                       "peso_kg": m.peso_kg} for m in movs],
            "acumulado_kg": acumulado, "pendiente_kg": pendiente,
            "estado_guias": "COMPLETAS" if pendiente == 0 else "INCOMPLETAS",
            "mensaje": "Guías completas" if pendiente == 0 else f"Guías incompletas: {kg(pendiente, 0)} kg pendientes"}


@router.get("/mp/pedidos/{pid}/guias")
def guias_del_pedido(pid: int, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    p = db.get(PedidoMP, pid)
    if p is None:
        not_found("el pedido de MP", pid)
    return {**row(p, "id", "codigo", "proveedor", "articulo", "cantidad_kg", "origen"), **estado_guias(db, p)}


# RF-09 / RF-28 -------------------------------------------------------
@router.get("/mp/movimientos")
def listar_movimientos(lote: str | None = None, db: Session = Depends(get_db),
                       user: Usuario = Depends(current_user)):
    q = select(MovimientoMP).order_by(MovimientoMP.id.desc())
    if lote:
        q = q.where(MovimientoMP.lote == lote)
    return [mov_dict(m, db) for m in db.scalars(q)]


def asegurar_lote(db: Session, codigo: str, articulo: str, pedido_mp_id=None) -> LoteMP:
    lote = db.get(LoteMP, codigo)
    if lote is None:
        lote = LoteMP(codigo=codigo, articulo=articulo, pedido_mp_id=pedido_mp_id, creado_en=clock.now())
        db.add(lote)
    elif lote.articulo != articulo:
        raise HTTPException(422, f"El lote {codigo} es de {lote.articulo}, no de {articulo}.")
    return lote


@router.post("/mp/ingresos", status_code=201)
def registrar_ingreso(data: IngresoIn, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    por_suplente = autorizar_ingreso(db, user, "registrar ingreso de MP")
    art = articulo_valido(db, data.articulo, TIPOS_MP)
    if data.pedido_mp_id is not None:
        p = db.get(PedidoMP, data.pedido_mp_id)
        if p is None:
            raise HTTPException(422, "Pedido de MP inexistente.")
        if p.articulo != data.articulo:
            raise HTTPException(422, f"El pedido {p.codigo} es de {p.articulo}.")
    if data.fecha_recepcion > clock.now().date():
        raise HTTPException(422, "La fecha de recepción no puede ser futura.")
    lote = asegurar_lote(db, data.lote, data.articulo, data.pedido_mp_id)
    if lote.cerrado_en:
        conflict(f"El lote {lote.codigo} está cerrado.")
    m = MovimientoMP(tipo="INGRESO", registrado_por=user.id, registrado_en=clock.now(),
                     por_suplente=por_suplente, **data.model_dump())
    db.add(m)
    mover_kardex(db, user, "MP", art, "INGRESO", data.peso_kg, referencia=f"Guía {data.guia}",
                 lote=data.lote, motivo=data.motivo)
    db.flush()
    audit(db, user, "registrar ingreso MP" + (" (suplente)" if por_suplente else ""), "movimiento_mp", m.id,
          despues={**data.model_dump(), "fecha_registro": m.registrado_en})
    db.commit()
    return mov_dict(m, db)


@router.post("/mp/salidas", status_code=201)
def registrar_salida(data: SalidaIn, db: Session = Depends(get_db),
                     user: Usuario = Depends(require_roles("ALMACEN", accion="registrar salida de MP",
                                                           entidad="movimiento_mp"))):
    art = articulo_valido(db, data.articulo, TIPOS_MP)
    lote = db.get(LoteMP, data.lote)
    if lote is None or lote.articulo != data.articulo:
        raise HTTPException(422, f"El lote {data.lote} no existe para {data.articulo}.")
    if data.orden_id is not None and db.get(OrdenTrabajo, data.orden_id) is None:
        raise HTTPException(422, "Orden de trabajo inexistente.")
    saldo_lote = saldo_kardex(db, "MP", data.articulo, data.lote)
    if data.peso_kg > saldo_lote + 1e-9:
        conflict(f"Saldo insuficiente en el lote {data.lote}: {kg(saldo_lote, 2)} kg.")
    m = MovimientoMP(tipo="SALIDA", registrado_por=user.id, registrado_en=clock.now(),
                     fecha_recepcion=None, guia=None, **data.model_dump())
    db.add(m)
    mover_kardex(db, user, "MP", art, "SALIDA", data.peso_kg, referencia=f"Parte {data.parte}",
                 lote=data.lote, motivo=data.motivo)
    db.flush()
    audit(db, user, "registrar salida MP", "movimiento_mp", m.id, despues=data.model_dump())
    db.commit()
    return mov_dict(m, db)


# RF-27 ---------------------------------------------------------------
@router.get("/mp/lotes")
def listar_lotes(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return [lote_dict(l) for l in db.scalars(select(LoteMP).order_by(LoteMP.creado_en.desc()))]


@router.post("/mp/lotes-importados", status_code=201)
def registrar_lote_importado(data: LoteImportadoIn, db: Session = Depends(get_db),
                             user: Usuario = Depends(current_user)):
    por_suplente = autorizar_ingreso(db, user, "registrar lote importado")
    p = db.get(PedidoMP, data.pedido_mp_id)
    if p is None:
        raise HTTPException(422, "Pedido de MP inexistente.")
    if p.origen != "IMPORTADO":
        raise HTTPException(422, f"El pedido {p.codigo} no es de importación.")
    if db.get(LoteMP, data.codigo):
        conflict(f"El lote {data.codigo} ya existe.")
    if data.impurezas_kg >= data.bruto_kg:
        raise HTTPException(422, "Las impurezas deben ser menores que el peso bruto (campo «impurezas_kg»).")
    art = articulo_valido(db, p.articulo, TIPOS_MP)
    neto = round(data.bruto_kg - data.impurezas_kg, 3)
    esperado = data.esperado_kg or p.cantidad_kg
    dif = round(neto - esperado, 3)
    lote = LoteMP(codigo=data.codigo, articulo=p.articulo, pedido_mp_id=p.id, importado=True,
                  cubiculo=data.cubiculo, bruto_kg=data.bruto_kg, impurezas_kg=data.impurezas_kg,
                  neto_kg=neto, esperado_kg=esperado, diferencia_kg=dif,
                  estado="CON_DIFERENCIA" if dif < 0 else "NETO_REGISTRADO", creado_en=clock.now())
    db.add(lote)
    m = MovimientoMP(tipo="INGRESO", articulo=p.articulo, pedido_mp_id=p.id, guia=data.guia,
                     parte=f"CUB-{data.cubiculo}", peso_kg=neto, lote=data.codigo,
                     motivo="Ingreso de lote importado (neto de impurezas)",
                     fecha_recepcion=data.fecha_recepcion, registrado_por=user.id,
                     registrado_en=clock.now(), por_suplente=por_suplente)
    db.add(m)
    mover_kardex(db, user, "MP", art, "INGRESO", neto, referencia=f"Guía {data.guia}", lote=data.codigo,
                 motivo="Lote importado")
    if dif < 0:  # IF-08: la diferencia se marca para Compras; la decisión es humana (RNF-O-01)
        db.add(Aviso(destinatario_rol="COMPRAS", tipo="LOTE_CON_DIFERENCIA", creado_en=clock.now(),
                     mensaje=f"Lote {data.codigo} (pedido {p.codigo}): neto {kg(neto, 0)} kg frente a "
                             f"{kg(esperado, 0)} kg esperados; diferencia {kg(dif, 0)} kg. Decida reposición o nota de crédito."))
    audit(db, user, "registrar lote importado", "lote_mp", data.codigo, despues=lote_dict(lote))
    db.commit()
    return lote_dict(lote)


@router.post("/compras/lotes/{codigo}/decision")
def decision_compras(codigo: str, data: DecisionIn, db: Session = Depends(get_db),
                     user: Usuario = Depends(require_roles("COMPRAS", accion="decidir diferencia de lote",
                                                           entidad="lote_mp"))):
    lote = db.get(LoteMP, codigo)
    if lote is None:
        not_found("el lote", codigo)
    if lote.estado != "CON_DIFERENCIA":
        conflict(f"El lote {codigo} no tiene una diferencia pendiente (está {lote.estado}).")
    lote.estado, lote.decision_compras, lote.nota_compras = "CERRADO", data.decision, data.nota
    audit(db, user, "decidir diferencia", "lote_mp", codigo, antes={"estado": "CON_DIFERENCIA"},
          despues=data.model_dump())
    db.commit()
    return lote_dict(lote)


@router.post("/mp/lotes/{codigo}/cerrar")
def cerrar_lote(codigo: str, db: Session = Depends(get_db),
                user: Usuario = Depends(require_roles("ALMACEN", accion="cerrar lote de MP", entidad="lote_mp"))):
    lote = db.get(LoteMP, codigo)
    if lote is None:
        not_found("el lote", codigo)
    if lote.cerrado_en:
        conflict("El lote ya está cerrado.")
    lote.cerrado_en = clock.now()
    audit(db, user, "cerrar lote", "lote_mp", codigo, despues={"cerrado_en": lote.cerrado_en})
    db.commit()
    return lote_dict(lote)


# RF-10 ---------------------------------------------------------------
@router.get("/mp/conciliacion")
def conciliacion(lote: str | None = None, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    q = select(LoteMP).order_by(LoteMP.codigo)
    if lote:
        q = q.where(LoteMP.codigo == lote)
    out = []
    for l in db.scalars(q):
        movs = list(db.scalars(select(MovimientoMP).where(MovimientoMP.lote == l.codigo)))
        recibido = round(sum(m.peso_kg for m in movs if m.tipo == "INGRESO"), 3)
        entregado = round(sum(m.peso_kg for m in movs if m.tipo == "SALIDA"), 3)
        consumido = round(sum(c.kilos for c in db.scalars(
            select(Consumo).join(HojaProduccion).where(Consumo.lote_mp == l.codigo,
                                                       HojaProduccion.estado != "ANULADO"))), 3)
        faltan = []
        if recibido == 0:
            faltan.append("sin ingreso registrado")
        if entregado > 0 and consumido == 0:
            faltan.append("entregas sin consumos en hojas")
        humedad = round(recibido - entregado, 3) if l.cerrado_en else None
        out.append({"lote": l.codigo, "articulo": l.articulo, "importado": l.importado,
                    "recibido_kg": recibido, "entregado_kg": entregado, "consumido_kg": consumido,
                    "saldo_almacen_kg": round(recibido - entregado, 3),
                    "diferencia_entrega_consumo_kg": round(entregado - consumido, 3),
                    "perdida_humedad_kg": humedad, "cerrado": bool(l.cerrado_en),
                    "estado_conciliacion": "NO CONCILIABLE: " + "; ".join(faltan) if faltan else "CONCILIADO"})
    return out
