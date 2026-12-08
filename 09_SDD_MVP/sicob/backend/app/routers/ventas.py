"""Pedidos, disponibilidad, órdenes de trabajo, despacho y entrega: RF-19..RF-23."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import clock
from ..common import kg, KgPos, Texto, alias, conflict, not_found, row
from ..db import get_db
from ..models import Articulo, Despacho, OrdenTrabajo, Pedido, Usuario
from ..security import audit, current_user, deny, require_roles
from ..services import articulo_valido, mover_kardex, pendiente_de_parte, saldo_kardex, siguiente_codigo

router = APIRouter(prefix="/api", tags=["Ventas y órdenes"])


class PedidoIn(BaseModel):
    cliente: Texto
    producto: str
    medida: str = Field(min_length=1, max_length=30)
    espesor: str = Field(min_length=1, max_length=30)
    color: str = Field(min_length=1, max_length=30)
    cantidad_kg: KgPos
    fecha_solicitada: date
    fecha_comprometida: date


class OrdenIn(BaseModel):
    pedido_id: int | None = None
    para_stock: bool = False
    decision_gerencia: str | None = Field(default=None, max_length=200)
    producto: str
    medida: str = Field(min_length=1, max_length=30)
    color: str = Field(min_length=1, max_length=30)
    cantidad_kg: KgPos
    resina_virgen: bool = False

    @model_validator(mode="after")
    def vinculo(self):
        if self.pedido_id is None and not self.para_stock:
            raise ValueError("La orden debe vincularse a un pedido o a una orden para stock de la Gerencia.")
        if self.pedido_id is not None and self.para_stock:
            raise ValueError("Una orden no puede ser a la vez de pedido y para stock.")
        return self


class DespachoIn(BaseModel):
    pedido_id: int
    guia: str = Field(min_length=1, max_length=30)
    parte_salida: str = Field(min_length=1, max_length=30)
    kilos: KgPos


class EntregaIn(BaseModel):
    fecha_entrega_real: date


def despachado(db: Session, pedido_id: int) -> float:
    return round(float(db.scalar(select(func.coalesce(func.sum(Despacho.kilos), 0.0))
                                 .where(Despacho.pedido_id == pedido_id)) or 0.0), 3)


def pedido_dict(p: Pedido, db: Session) -> dict:
    d = row(p, "id", "codigo", "cliente", "producto", "medida", "espesor", "color", "cantidad_kg",
            "fecha_solicitada", "fecha_comprometida", "fecha_entrega_real", "estado", "creado_en")
    d["vendedor"] = alias(p.vendedor)
    d["despachado_kg"] = despachado(db, p.id)
    if p.fecha_entrega_real:
        atraso = (p.fecha_entrega_real - p.fecha_comprometida).days
        d["dias_atraso"] = atraso
        d["cumplimiento"] = "A TIEMPO" if atraso <= 0 else f"CON ATRASO ({atraso} d)"
    return d


# RF-19 ---------------------------------------------------------------
@router.get("/pedidos")
def listar_pedidos(estado: str | None = None, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    q = select(Pedido).order_by(Pedido.id.desc())
    if estado:
        q = q.where(Pedido.estado == estado)
    if user.rol == "VENDEDOR":  # cada vendedor ve su cartera
        q = q.where(Pedido.vendedor_id == user.id)
    return [pedido_dict(p, db) for p in db.scalars(q)]


@router.post("/pedidos", status_code=201)
def crear_pedido(data: PedidoIn, db: Session = Depends(get_db),
                 user: Usuario = Depends(require_roles("VENDEDOR", accion="registrar pedido", entidad="pedido"))):
    articulo_valido(db, data.producto, {"PT"}, campo="producto")
    p = Pedido(codigo=siguiente_codigo(db, Pedido, "PED"), vendedor_id=user.id, creado_en=clock.now(),
               estado="REGISTRADO", **data.model_dump())
    db.add(p)
    db.flush()
    audit(db, user, "registrar pedido", "pedido", p.codigo, despues=data.model_dump())
    db.commit()
    db.refresh(p)
    return pedido_dict(p, db)


# RF-20 ---------------------------------------------------------------
@router.get("/disponibilidad")
def disponibilidad(producto: str | None = None, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    q = select(Articulo).where(Articulo.tipo == "PT").order_by(Articulo.codigo)
    if producto:
        articulo_valido(db, producto, {"PT"}, campo="producto")
        q = q.where(Articulo.codigo == producto)
    out = []
    for a in db.scalars(q):
        disp = saldo_kardex(db, "APT", a.codigo)
        pend = pendiente_de_parte(db, a.codigo)
        out.append({"producto": a.codigo, "descripcion": a.descripcion, "disponible_kg": disp,
                    "pendiente_de_parte_kg": pend,
                    "mensaje": "Sin saldo disponible" if disp <= 0 else f"{kg(disp, 0)} kg disponibles"})
    return out


# RF-21 ---------------------------------------------------------------
@router.get("/ordenes")
def listar_ordenes(estado: str | None = None, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    q = select(OrdenTrabajo).order_by(OrdenTrabajo.id.desc())
    if estado:
        q = q.where(OrdenTrabajo.estado == estado)
    return [row(o, "id", "codigo", "tipo", "pedido_id", "decision_gerencia", "producto", "medida", "color",
                "cantidad_kg", "resina_virgen", "estado", "creado_en",
                pedido=o.pedido.codigo if o.pedido else None) for o in db.scalars(q)]


@router.post("/ordenes", status_code=201)
def crear_orden(data: OrdenIn, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    if data.para_stock:
        if user.rol != "GERENTE":
            deny(db, user, "ordenar producción para stock", "orden_trabajo")
        if not (data.decision_gerencia or "").strip():
            raise HTTPException(422, "Registre la decisión de la Gerencia (campo «decision_gerencia»).")
    else:
        if user.rol != "JEFATURA_PLANTA":
            deny(db, user, "registrar orden de trabajo de pedido", "orden_trabajo")
        p = db.get(Pedido, data.pedido_id)
        if p is None:
            raise HTTPException(422, "Pedido inexistente (campo «pedido_id»).")
        if p.estado not in ("REGISTRADO", "EN_PRODUCCION"):
            conflict(f"El pedido {p.codigo} está {p.estado}.")
        p.estado = "EN_PRODUCCION"
    articulo_valido(db, data.producto, {"PT", "PELETIZADO"}, campo="producto")
    o = OrdenTrabajo(codigo=siguiente_codigo(db, OrdenTrabajo, "OT"), tipo="STOCK" if data.para_stock else "PEDIDO",
                     pedido_id=data.pedido_id, decision_gerencia=data.decision_gerencia, producto=data.producto,
                     medida=data.medida, color=data.color, cantidad_kg=data.cantidad_kg,
                     resina_virgen=data.resina_virgen, creado_por=user.id, creado_en=clock.now())
    db.add(o)
    db.flush()
    audit(db, user, "registrar orden de trabajo", "orden_trabajo", o.codigo, despues=data.model_dump())
    db.commit()
    return row(o, "id", "codigo", "tipo", "pedido_id", "producto", "cantidad_kg", "estado")


@router.post("/ordenes/{oid}/cerrar")
def cerrar_orden(oid: int, db: Session = Depends(get_db),
                 user: Usuario = Depends(require_roles("JEFATURA_PLANTA", "GERENTE", accion="cerrar orden",
                                                       entidad="orden_trabajo"))):
    o = db.get(OrdenTrabajo, oid)
    if o is None:
        not_found("la orden", oid)
    if o.estado != "ABIERTA":
        conflict("La orden ya está cerrada.")
    o.estado = "CERRADA"
    audit(db, user, "cerrar orden", "orden_trabajo", o.codigo, antes={"estado": "ABIERTA"},
          despues={"estado": "CERRADA"})
    db.commit()
    return {"codigo": o.codigo, "estado": o.estado}


# RF-22 ---------------------------------------------------------------
@router.get("/despachos")
def listar_despachos(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return [row(d, "id", "pedido_id", "guia", "parte_salida", "kilos", "registrado_en",
                pedido=db.get(Pedido, d.pedido_id).codigo, registrado_por=alias(db.get(Usuario, d.registrado_por)))
            for d in db.scalars(select(Despacho).order_by(Despacho.id.desc()))]


@router.post("/despachos", status_code=201)
def despachar(data: DespachoIn, db: Session = Depends(get_db),
              user: Usuario = Depends(require_roles("ALMACEN", accion="registrar despacho", entidad="despacho"))):
    p = db.get(Pedido, data.pedido_id)
    if p is None:
        not_found("el pedido", data.pedido_id)
    if p.estado in ("ENTREGADO_CERRADO", "DESPACHADO"):
        conflict(f"El pedido {p.codigo} está {p.estado}.")
    art = db.get(Articulo, p.producto)
    mover_kardex(db, user, "APT", art, "SALIDA", data.kilos, referencia=f"Pedido {p.codigo} / Guía {data.guia}",
                 motivo=f"Despacho — parte de salida {data.parte_salida}")
    d = Despacho(registrado_por=user.id, registrado_en=clock.now(), **data.model_dump())
    db.add(d)
    db.flush()
    total = despachado(db, p.id)
    p.estado = "DESPACHADO" if total >= p.cantidad_kg - 1e-9 else "DESPACHO_PARCIAL"
    audit(db, user, "registrar despacho", "despacho", d.id, despues={**data.model_dump(), "pedido": p.codigo})
    db.commit()
    return pedido_dict(p, db)


# RF-23 ---------------------------------------------------------------
@router.post("/pedidos/{pid}/entrega")
def registrar_entrega(pid: int, data: EntregaIn, db: Session = Depends(get_db),
                      user: Usuario = Depends(require_roles("VENDEDOR", "ALMACEN", accion="registrar entrega",
                                                            entidad="pedido"))):
    p = db.get(Pedido, pid)
    if p is None:
        not_found("el pedido", pid)
    if p.estado not in ("DESPACHADO", "DESPACHO_PARCIAL"):
        conflict(f"Solo se cierra un pedido despachado; el pedido {p.codigo} está {p.estado}.")
    if data.fecha_entrega_real > clock.now().date():
        raise HTTPException(422, "La fecha real de entrega no puede ser futura.")
    antes = p.estado
    p.fecha_entrega_real, p.estado = data.fecha_entrega_real, "ENTREGADO_CERRADO"
    audit(db, user, "registrar entrega y cerrar", "pedido", p.codigo, antes={"estado": antes},
          despues={"estado": p.estado, "fecha_entrega_real": data.fecha_entrega_real})
    db.commit()
    return pedido_dict(p, db)
