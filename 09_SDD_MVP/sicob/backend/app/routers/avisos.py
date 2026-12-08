"""Avisos de partes pendientes (RF-06) y otros avisos por rol (IF-08)."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..common import kg, alias, not_found, row
from ..db import get_db
from ..models import Aviso, HojaProduccion, Usuario
from ..security import audit, current_user
from ..services import totales_hoja, vencio_plazo

router = APIRouter(prefix="/api/avisos", tags=["Avisos"])
TURNOS = {"DIA": "día", "NOCHE": "noche"}
PENDIENTES = ("BORRADOR", "INCOMPLETO", "NO_CUADRA", "PENDIENTE_FIRMA")


def revisar_pendientes(db: Session) -> int:
    """Genera un aviso por cada hoja que venció el plazo R7 sin quedar firmada. No bloquea ni devuelve
    la hoja: la decisión sigue en la Jefatura de Planta (DEC-03, RNF-O-01)."""
    ahora = clock.now()
    creados = 0
    ya = {a.hoja_id for a in db.scalars(select(Aviso).where(Aviso.tipo == "PARTE_PENDIENTE"))}
    for h in db.scalars(select(HojaProduccion).where(HojaProduccion.estado.in_(PENDIENTES))):
        if h.id in ya or not vencio_plazo(db, h, ahora):
            continue
        if h.estado == "NO_CUADRA":
            motivo = f"no cuadra (diferencia {kg(h.diferencia_kg, 2)} kg)"
        elif h.estado == "INCOMPLETO":
            motivo = f"incompleta (falta: {h.faltantes})"
        elif h.estado == "PENDIENTE_FIRMA":
            motivo = "sin V°B° del responsable"
        else:
            motivo = "sin cerrar"
        db.add(Aviso(destinatario_rol="JEFATURA_PLANTA", hoja_id=h.id, tipo="PARTE_PENDIENTE", creado_en=ahora,
                     mensaje=f"Hoja {h.codigo} — {h.fecha.isoformat()} turno {TURNOS.get(h.turno, 'sin turno')}, máquina {h.maquina or '¿?'}, "
                             f"responsable {alias(h.responsable) or 'sin asignar'}: {motivo}."))
        creados += 1
    if creados:
        db.commit()
    return creados


@router.get("")
def mis_avisos(solo_no_leidos: bool = False, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    revisar_pendientes(db)
    q = select(Aviso).where(Aviso.destinatario_rol == user.rol).order_by(Aviso.id.desc())
    if solo_no_leidos:
        q = q.where(Aviso.leido.is_(False))
    return [row(a, "id", "tipo", "hoja_id", "mensaje", "creado_en", "leido") for a in db.scalars(q)]


@router.post("/revisar")
def revisar(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    return {"avisos_creados": revisar_pendientes(db)}


@router.post("/{aid}/leido")
def marcar_leido(aid: int, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    a = db.get(Aviso, aid)
    if a is None or a.destinatario_rol != user.rol:
        not_found("el aviso", aid)
    a.leido = True
    audit(db, user, "marcar aviso leído", "aviso", aid)
    db.commit()
    return {"ok": True}
