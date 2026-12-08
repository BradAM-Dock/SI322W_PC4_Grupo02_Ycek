"""Reglas de negocio reutilizables: parámetros, plazo R7, cuadre R8, Kardex, correlativos."""
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import clock, config
from .common import kg
from .models import (Articulo, HojaProduccion, MovimientoKardex, Parametro, RecepcionAPT,
                     Usuario)


# ------------------------------------------------------------------ parámetros
def param(db: Session, clave: str) -> str:
    p = db.get(Parametro, clave)
    return p.valor if p else config.DEFAULT_PARAMS[clave]


def param_float(db: Session, clave: str) -> float:
    return float(param(db, clave))


# ------------------------------------------------------------------ correlativos
def siguiente_codigo(db: Session, model, prefijo: str) -> str:
    n = db.scalar(select(func.count()).select_from(model)) or 0
    while True:
        n += 1
        codigo = f"{prefijo}-{n:05d}"
        if db.scalar(select(model).where(model.codigo == codigo)) is None:
            return codigo


# ------------------------------------------------------------------ artículos (RNF-I-01)
def articulo_valido(db: Session, codigo: str, tipos: set[str] | None = None, campo="articulo") -> Articulo:
    art = db.get(Articulo, codigo)
    if art is None or not art.activo:
        raise HTTPException(422, f"Código no registrado en el catálogo: {codigo} (campo «{campo}»).")
    if tipos and art.tipo not in tipos:
        raise HTTPException(422, f"El código {codigo} es de tipo {art.tipo}; se esperaba {', '.join(sorted(tipos))} (campo «{campo}»).")
    return art


# ------------------------------------------------------------------ turnos y plazo R7 (RF-05)
def cierre_de_turno(db: Session, fecha: date, turno: str) -> datetime:
    ini = config.parse_hhmm(param(db, f"turno_{turno}_inicio"))
    fin = config.parse_hhmm(param(db, f"turno_{turno}_fin"))
    cierre = datetime.combine(fecha, fin)
    if fin <= ini:  # el turno cruza la medianoche (turno noche)
        cierre += timedelta(days=1)
    return cierre


def clasificar_plazo(db: Session, hoja: HojaProduccion, firmado_en: datetime) -> str:
    limite = hoja.cierre_turno + timedelta(minutes=param_float(db, "plazo_parte_min"))
    return "A_TIEMPO" if firmado_en <= limite else "FUERA_DE_PLAZO"


def vencio_plazo(db: Session, hoja: HojaProduccion, ahora: datetime | None = None) -> bool:
    if hoja.cierre_turno is None:
        return False
    ahora = ahora or clock.now()
    return ahora > hoja.cierre_turno + timedelta(minutes=param_float(db, "plazo_parte_min"))


# ------------------------------------------------------------------ cuadre R8 (RF-24)
def totales_hoja(h: HojaProduccion) -> dict:
    ingreso = round(h.saldo_inicial_kg + sum(c.kilos for c in h.consumos), 3)
    pt = sum(p.pt_kg for p in h.producciones)
    merma = sum(p.merma_kg for p in h.producciones)
    desp = sum(p.desperdicio_kg for p in h.producciones)
    evap = sum(p.evaporacion_kg for p in h.producciones)
    saldo = sum(p.saldo_maquina_kg for p in h.producciones)
    salidas = round(pt + merma + desp + evap + saldo, 3)
    return {"ingreso_kg": ingreso, "pt_kg": round(pt, 3), "merma_kg": round(merma, 3),
            "desperdicio_kg": round(desp, 3), "evaporacion_kg": round(evap, 3),
            "saldo_maquina_kg": round(saldo, 3), "salidas_kg": salidas,
            "diferencia_kg": round(ingreso - salidas, 3)}


CAMPOS_R2 = [("turno", "turno"), ("responsable_id", "responsable"), ("etapa", "etapa"),
             ("maquina", "máquina"), ("orden_id", "orden de trabajo")]


def faltantes_r2(h: HojaProduccion) -> list[str]:
    return [nombre for attr, nombre in CAMPOS_R2 if getattr(h, attr) in (None, "")]


def evaluar_cierre(db: Session, h: HojaProduccion) -> dict:
    """RF-03 + RF-24: verifica obligatorios y luego el cuadre de kilos."""
    falt = faltantes_r2(h)
    if not h.producciones:
        falt.append("registro de producción")
    if falt:
        h.estado, h.faltantes, h.cuadre_ok, h.diferencia_kg = "INCOMPLETO", ", ".join(falt), None, None
        return {"estado": h.estado, "faltantes": falt}
    t = totales_hoja(h)
    tol_pct = param_float(db, "tolerancia_cuadre_pct")
    permitido = round(abs(t["ingreso_kg"]) * tol_pct / 100.0, 3)
    ok = abs(t["diferencia_kg"]) <= permitido
    h.faltantes, h.cuadre_ok, h.diferencia_kg, h.tolerancia_aplicada = None, ok, t["diferencia_kg"], tol_pct
    h.estado = "PENDIENTE_FIRMA" if ok else "NO_CUADRA"
    return {"estado": h.estado, "faltantes": [], "cuadre_ok": ok, "tolerancia_pct": tol_pct,
            "tolerancia_kg": permitido, **t}


# ------------------------------------------------------------------ Kardex
def saldo_kardex(db: Session, almacen: str, articulo: str, lote: str | None = None) -> float:
    q = select(MovimientoKardex).where(MovimientoKardex.almacen == almacen,
                                       MovimientoKardex.articulo == articulo)
    if lote is not None:
        q = q.where(MovimientoKardex.lote == lote)
    s = 0.0
    for m in db.scalars(q):
        s += m.kilos if m.tipo == "INGRESO" else -m.kilos
    return round(s, 3)


def mover_kardex(db: Session, user: Usuario, almacen: str, art: Articulo, tipo: str, kilos: float,
                 referencia: str, lote: str | None = None, motivo: str | None = None) -> MovimientoKardex:
    if tipo == "SALIDA":
        saldo = saldo_kardex(db, almacen, art.codigo)
        if kilos > saldo + 1e-9:
            raise HTTPException(409, f"Saldo insuficiente de {art.codigo} en {almacen}: saldo {kg(saldo, 2)} kg, "
                                     f"solicitado {kg(kilos, 2)} kg.")
    m = MovimientoKardex(almacen=almacen, articulo=art.codigo, tipo=tipo, kilos=kilos, lote=lote,
                         cuenta=art.cuenta, referencia=referencia, motivo=motivo,
                         creado_por=user.id, creado_en=clock.now())
    db.add(m)
    db.flush()
    return m


def pendiente_de_parte(db: Session, producto: str) -> float:
    q = select(func.coalesce(func.sum(RecepcionAPT.kilos_recibidos), 0.0)).where(
        RecepcionAPT.producto == producto, RecepcionAPT.estado == "RECIBIDO_PENDIENTE_DE_PARTE")
    return round(float(db.scalar(q) or 0.0), 3)
