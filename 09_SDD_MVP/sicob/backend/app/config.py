"""Configuración del SICOB (MVP).

Todos los valores numéricos de negocio (tolerancia de cuadre, plazo R7, horario de
turnos, cuentas contables) son PARÁMETROS ILUSTRATIVOS: la ERS los deja pendientes
de confirmación por la empresa (Q-24, Q-25, EE-04). Se pueden cambiar sin tocar código.
"""
import os
from datetime import time

DATABASE_URL = os.environ.get("SICOB_DB", "sqlite:///./sicob.db")
VERSION = "1.0.0"
SESSION_HOURS = int(os.environ.get("SICOB_SESSION_HOURS", "12"))

# Valores por defecto de los parámetros editables (tabla `parametro`).
DEFAULT_PARAMS = {
    # RF-24 / Q-24: tolerancia de cuadre en % del ingreso. La fija Costos.
    "tolerancia_cuadre_pct": "1.0",
    # RF-05 / R7: plazo para firmar el parte después del cierre del turno (minutos).
    "plazo_parte_min": "60",
    # Horario de turnos (EE-04: lunes a sábado). Ilustrativo.
    "turno_DIA_inicio": "07:00",
    "turno_DIA_fin": "19:00",
    "turno_NOCHE_inicio": "19:00",
    "turno_NOCHE_fin": "07:00",
}


def parse_hhmm(value: str) -> time:
    h, m = value.split(":")
    return time(int(h), int(m))
