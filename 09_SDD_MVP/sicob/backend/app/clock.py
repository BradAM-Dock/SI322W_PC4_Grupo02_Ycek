"""Reloj del sistema. Las pruebas lo fijan para verificar R7 (RF-05) y avisos (RF-06)."""
from datetime import datetime

_fixed: datetime | None = None


def now() -> datetime:
    return _fixed if _fixed is not None else datetime.now().replace(microsecond=0)


def set_now(value: datetime | None):
    global _fixed
    _fixed = value
