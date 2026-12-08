"""SICOB — Sistema de Control de Operaciones y Bobinas (MVP, PC4 Grupo 02).

Arranque:  uvicorn app.main:app --reload   (desde la carpeta backend)
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, db
from .routers import admin, auth, avisos, calidad, costos, hojas, inventario, materia_prima, peletizado, ventas

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

MENSAJES = {
    "missing": "es obligatorio",
    "float_parsing": "debe ser un número",
    "float_type": "debe ser un número",
    "int_parsing": "debe ser un número entero",
    "greater_than": "debe ser mayor que 0",
    "greater_than_equal": "no puede ser negativo",
    "less_than_equal": "supera el máximo permitido",
    "string_too_short": "no puede estar vacío",
    "string_too_long": "es demasiado largo",
    "string_pattern_mismatch": "tiene un formato no permitido",
    "date_from_datetime_parsing": "no es una fecha válida (AAAA-MM-DD)",
    "date_parsing": "no es una fecha válida (AAAA-MM-DD)",
    "bool_parsing": "debe ser sí o no",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    from .seed import init_db
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="SICOB — API", version=config.VERSION, lifespan=lifespan,
                  description="Sistema de Control de Operaciones y Bobinas (MVP académico, datos sintéticos).")

    @app.exception_handler(RequestValidationError)
    async def validacion(request: Request, exc: RequestValidationError):
        campos = []
        for e in exc.errors():
            campo = ".".join(str(x) for x in e["loc"] if x not in ("body", "query", "path"))
            if e["type"] == "literal_error":
                txt = f"valor no permitido (se esperaba {e.get('ctx', {}).get('expected', '')})"
            elif e["type"] == "value_error":
                txt = str(e.get("ctx", {}).get("error", e["msg"]))
            else:
                txt = MENSAJES.get(e["type"], e["msg"])
            campos.append({"campo": campo or "(datos)", "error": txt})
        detalle = "; ".join(f"«{c['campo']}» {c['error']}" if c["campo"] != "(datos)" else c["error"] for c in campos)
        return JSONResponse(status_code=422, content={"detail": f"Datos inválidos: {detalle}.", "campos": campos})

    for r in (auth, hojas, inventario, materia_prima, peletizado, calidad, ventas, costos, avisos, admin):
        app.include_router(r.router)

    @app.get("/api/salud", tags=["Sistema"])
    def salud():
        return {"sistema": "SICOB", "version": config.VERSION, "estado": "operativo"}

    if FRONTEND.exists():
        app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(FRONTEND / "index.html")

    return app


app = create_app()
