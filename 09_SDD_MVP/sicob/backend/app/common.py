"""Tipos y utilidades compartidas por los routers."""
from datetime import date, datetime
from typing import Annotated

from fastapi import HTTPException
from pydantic import Field

from .models import Usuario

# RNF-I-01: cantidades numéricas, positivas, en kg.
KgPos = Annotated[float, Field(gt=0, le=1_000_000, description="kilogramos (> 0)")]
KgNoNeg = Annotated[float, Field(ge=0, le=1_000_000, description="kilogramos (>= 0)")]
Texto = Annotated[str, Field(min_length=1, max_length=200)]


def fmt(v):
    if isinstance(v, datetime):
        return v.isoformat(sep=" ", timespec="minutes")
    if isinstance(v, date):
        return v.isoformat()
    return v


def row(obj, *campos, **extra) -> dict:
    d = {c: fmt(getattr(obj, c)) for c in campos}
    d.update(extra)
    return d


def alias(u: Usuario | None) -> str | None:
    """RNF-S-03: en pantallas y reportes solo se muestra el alias de rol."""
    return u.alias if u else None


def not_found(entidad: str, ident):
    raise HTTPException(404, f"No existe {entidad} {ident}.")


def conflict(msg: str):
    raise HTTPException(409, msg)


def kg(v: float, dec: int = 0) -> str:
    """Formato peruano de kilos: separador de miles con espacio fino y coma decimal."""
    txt = f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")
    return txt
