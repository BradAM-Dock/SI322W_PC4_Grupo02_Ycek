"""Consolidado para Costos y archivo para Contasis (RF-12, RF-13), indicadores (RF-14), parámetros."""
import csv
import io
from collections import defaultdict
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock, config
from ..common import kg, alias, not_found, row
from ..db import get_db
from ..models import Consolidado, HojaProduccion, Parametro, Usuario
from ..security import audit, current_user, deny, require_roles
from ..services import siguiente_codigo, totales_hoja

router = APIRouter(prefix="/api", tags=["Costos e indicadores"])
PENDIENTES = ("BORRADOR", "INCOMPLETO", "NO_CUADRA", "PENDIENTE_FIRMA")


class PeriodoIn(BaseModel):
    desde: date
    hasta: date


def semana(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-S{w:02d}"


def hojas_periodo(db: Session, desde: date, hasta: date):
    if hasta < desde:
        raise HTTPException(422, "El fin del período es anterior al inicio.")
    return list(db.scalars(select(HojaProduccion).where(HojaProduccion.fecha >= desde,
                                                        HojaProduccion.fecha <= hasta)
                           .order_by(HojaProduccion.fecha, HojaProduccion.id)))


def elegible(h: HojaProduccion) -> bool:
    return h.estado == "COMPLETO_FIRMADO" and bool(h.cuadre_ok) and h.consolidado_id is None


def lineas_contasis(hojas) -> list[dict]:
    """Líneas del archivo de intercambio (formato provisional, Q-08). Una línea por artículo y concepto."""
    acc = defaultdict(float)
    nh = defaultdict(set)
    for h in hojas:
        base = (semana(h.fecha), h.etapa, h.lote, h.turno)
        for c in h.consumos:
            k = base + ("CONSUMO", c.articulo)
            acc[k] += c.kilos
            nh[k].add(h.codigo)
        for p in h.producciones:
            for concepto, valor in (("PRODUCCION_PT", p.pt_kg), ("MERMA", p.merma_kg),
                                    ("DESPERDICIO", p.desperdicio_kg), ("EVAPORACION", p.evaporacion_kg),
                                    ("SALDO_MAQUINA", p.saldo_maquina_kg)):
                if valor:
                    k = base + (concepto, p.producto)
                    acc[k] += valor
                    nh[k].add(h.codigo)
    return [{"semana": k[0], "etapa": k[1], "lote": k[2], "turno": k[3], "concepto": k[4],
             "codigo_articulo": k[5], "kilos": round(v, 3), "hojas": len(nh[k])}
            for k, v in sorted(acc.items())]


def resumen(hojas, pendientes) -> dict:
    por_etapa = defaultdict(lambda: defaultdict(float))
    for h in hojas:
        t = totales_hoja(h)
        e = por_etapa[h.etapa]
        e["hojas"] += 1
        for k in ("ingreso_kg", "pt_kg", "merma_kg", "desperdicio_kg", "evaporacion_kg", "saldo_maquina_kg"):
            e[k] += t[k]
    grupos = defaultdict(lambda: defaultdict(float))
    for h in hojas:
        t = totales_hoja(h)
        g = grupos[(h.etapa, h.lote, h.turno, semana(h.fecha))]
        g["hojas"] += 1
        for k in ("ingreso_kg", "pt_kg", "merma_kg", "desperdicio_kg", "evaporacion_kg", "saldo_maquina_kg"):
            g[k] += t[k]
    def limpio(d):
        return {kk: (int(vv) if kk == "hojas" else round(vv, 3)) for kk, vv in d.items()}

    return {
        "total_hojas": len(hojas),
        "por_etapa": [{"etapa": k, **limpio(v)} for k, v in sorted(por_etapa.items())],
        "grupos": [{"etapa": k[0], "lote": k[1], "turno": k[2], "semana": k[3],
                    **limpio(v)} for k, v in sorted(grupos.items())],
        "pendientes": [{"codigo": h.codigo, "fecha": h.fecha.isoformat(), "turno": h.turno, "etapa": h.etapa,
                        "estado": h.estado, "responsable": alias(h.responsable),
                        "motivo": h.faltantes or (f"Diferencia {kg(h.diferencia_kg, 2)} kg" if h.estado == "NO_CUADRA"
                                                  else "Sin V°B°" if h.estado == "PENDIENTE_FIRMA" else "Sin cerrar")}
                       for h in pendientes],
    }


COSTOS = ("COSTOS",)


# RF-12 ---------------------------------------------------------------
@router.get("/costos/consolidado")
def previsualizar(desde: date, hasta: date, db: Session = Depends(get_db),
                  user: Usuario = Depends(require_roles(*COSTOS, accion="consultar consolidado", entidad="consolidado"))):
    hs = hojas_periodo(db, desde, hasta)
    ok = [h for h in hs if elegible(h)]
    pend = [h for h in hs if h.estado in PENDIENTES]
    return {"desde": desde.isoformat(), "hasta": hasta.isoformat(), **resumen(ok, pend),
            "lineas": lineas_contasis(ok)}


@router.post("/costos/consolidados", status_code=201)
def confirmar(data: PeriodoIn, db: Session = Depends(get_db),
              user: Usuario = Depends(require_roles(*COSTOS, accion="confirmar consolidado", entidad="consolidado"))):
    hs = [h for h in hojas_periodo(db, data.desde, data.hasta) if elegible(h)]
    if not hs:
        raise HTTPException(409, "No hay hojas COMPLETO_FIRMADO y cuadradas sin consolidar en el período.")
    c = Consolidado(codigo=siguiente_codigo(db, Consolidado, "CON"), desde=data.desde, hasta=data.hasta,
                    total_hojas=len(hs), total_pt_kg=round(sum(totales_hoja(h)["pt_kg"] for h in hs), 3),
                    confirmado_por=user.id, confirmado_en=clock.now())
    db.add(c)
    db.flush()
    for h in hs:
        h.estado, h.consolidado_id = "CONSOLIDADO", c.id
    audit(db, user, "confirmar consolidado", "consolidado", c.codigo,
          despues={"hojas": [h.codigo for h in hs], "total_pt_kg": c.total_pt_kg})
    db.commit()
    return row(c, "id", "codigo", "desde", "hasta", "total_hojas", "total_pt_kg", "confirmado_en")


@router.get("/costos/consolidados")
def listar(db: Session = Depends(get_db),
           user: Usuario = Depends(require_roles(*COSTOS, "GERENTE", "CONTADOR", accion="listar consolidados",
                                                 entidad="consolidado"))):
    return [row(c, "id", "codigo", "desde", "hasta", "total_hojas", "total_pt_kg", "confirmado_en",
                confirmado_por=alias(db.get(Usuario, c.confirmado_por)))
            for c in db.scalars(select(Consolidado).order_by(Consolidado.id.desc()))]


@router.get("/costos/consolidados/{cid}")
def detalle(cid: int, db: Session = Depends(get_db),
            user: Usuario = Depends(require_roles(*COSTOS, "GERENTE", "CONTADOR", accion="ver consolidado",
                                                  entidad="consolidado"))):
    c = db.get(Consolidado, cid)
    if c is None:
        not_found("el consolidado", cid)
    hs = list(db.scalars(select(HojaProduccion).where(HojaProduccion.consolidado_id == c.id)))
    return {**row(c, "id", "codigo", "desde", "hasta", "total_hojas", "total_pt_kg", "confirmado_en"),
            **resumen(hs, []), "lineas": lineas_contasis(hs)}


# RF-13 ---------------------------------------------------------------
@router.get("/costos/consolidados/{cid}/archivo")
def archivo_contasis(cid: int, db: Session = Depends(get_db),
                     user: Usuario = Depends(require_roles(*COSTOS, accion="generar archivo Contasis",
                                                           entidad="consolidado"))):
    c = db.get(Consolidado, cid)
    if c is None:
        not_found("el consolidado", cid)
    hs = list(db.scalars(select(HojaProduccion).where(HojaProduccion.consolidado_id == c.id)))
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["consolidado", "semana", "etapa", "lote", "turno", "concepto", "codigo_articulo", "kilos", "hojas"])
    for l in lineas_contasis(hs):
        w.writerow([c.codigo, l["semana"], l["etapa"], l["lote"], l["turno"], l["concepto"], l["codigo_articulo"],
                    f"{l['kilos']:.3f}", l["hojas"]])
    audit(db, user, "generar archivo Contasis", "consolidado", c.codigo, commit=True)
    nombre = f"SICOB_{c.codigo}_{c.desde.isoformat()}_{c.hasta.isoformat()}.csv"
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


# RF-14 ---------------------------------------------------------------
@router.get("/kpi")
def indicadores(mes: str = Query(pattern=r"^\d{4}-\d{2}$"), db: Session = Depends(get_db),
                user: Usuario = Depends(require_roles("GERENTE", "COSTOS", accion="consultar indicadores",
                                                      entidad="kpi"))):
    y, m = map(int, mes.split("-"))
    ini = date(y, m, 1)
    fin = date(y + (m == 12), (m % 12) + 1, 1)
    hs = [h for h in db.scalars(select(HojaProduccion).where(HojaProduccion.fecha >= ini, HojaProduccion.fecha < fin))
          if h.estado != "ANULADO" and h.producciones]  # se excluyen anuladas y turnos sin producción
    grupos = defaultdict(list)
    for h in hs:
        grupos[(h.turno or "SIN TURNO", h.etapa or "SIN ETAPA")].append(h)

    def calc(lista):
        n = len(lista)
        a = sum(1 for h in lista if h.plazo == "A_TIEMPO")
        c = sum(1 for h in lista if h.cuadre_ok)
        return {"hojas": n, "a_tiempo": a, "cuadradas": c,
                "kpi01_pct": round(100 * a / n, 1) if n else None,
                "kpi10_pct": round(100 * c / n, 1) if n else None}

    return {"mes": mes, "total": calc(hs),
            "detalle": [{"turno": k[0], "etapa": k[1], **calc(v)} for k, v in sorted(grupos.items())],
            "nota": "KPI-01: hojas COMPLETO_FIRMADO a tiempo / hojas del mes. KPI-10: hojas cuadradas / hojas del mes. "
                    "Se excluyen anuladas y turnos sin producción. Las metas las fija la Gerencia (DEC-05)."}


# Parámetros ----------------------------------------------------------
QUIEN_EDITA = {"tolerancia_cuadre_pct": ("COSTOS",), "plazo_parte_min": ("GERENTE",),
               "turno_DIA_inicio": ("GERENTE",), "turno_DIA_fin": ("GERENTE",),
               "turno_NOCHE_inicio": ("GERENTE",), "turno_NOCHE_fin": ("GERENTE",)}


class ParamIn(BaseModel):
    valor: str


@router.get("/parametros")
def parametros(db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    out = []
    for k, v in config.DEFAULT_PARAMS.items():
        p = db.get(Parametro, k)
        out.append({"clave": k, "valor": p.valor if p else v, "edita": list(QUIEN_EDITA[k]),
                    "actualizado_por": p.actualizado_por if p else None,
                    "actualizado_en": p.actualizado_en.isoformat(sep=" ", timespec="minutes") if p and p.actualizado_en else None})
    return out


@router.put("/parametros/{clave}")
def cambiar_parametro(clave: str, data: ParamIn, db: Session = Depends(get_db), user: Usuario = Depends(current_user)):
    if clave not in QUIEN_EDITA:
        not_found("el parámetro", clave)
    if user.rol not in QUIEN_EDITA[clave]:
        deny(db, user, f"cambiar parámetro {clave}", "parametro", clave)
    valor = data.valor.strip()
    try:
        if clave in ("tolerancia_cuadre_pct", "plazo_parte_min"):
            if not 0 <= float(valor) <= (20 if clave.startswith("tol") else 1440):
                raise ValueError
        else:
            config.parse_hhmm(valor)
    except Exception:
        raise HTTPException(422, f"Valor inválido para {clave}: {valor}")
    p = db.get(Parametro, clave)
    antes = p.valor if p else config.DEFAULT_PARAMS[clave]
    if p is None:
        p = Parametro(clave=clave, valor=valor)
        db.add(p)
    p.valor, p.actualizado_por, p.actualizado_en = valor, user.username, clock.now()
    audit(db, user, "cambiar parámetro", "parametro", clave, antes=antes, despues=valor)
    db.commit()
    return {"clave": clave, "valor": valor}
