"""Infraestructura de pruebas: base SQLite en memoria nueva por prueba, reloj controlado y
utilidades para armar escenarios con DATOS SINTÉTICOS."""
import os
import sys
from datetime import datetime
from pathlib import Path

os.environ["SICOB_DB"] = "sqlite://"  # base en memoria, antes de importar la app
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import clock, config, db  # noqa: E402
from app.db import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import DEMO_PASSWORD, init_db  # noqa: E402

config.SESSION_HOURS = 24 * 365


class Api:
    def __init__(self, client: TestClient):
        self.c = client
        self._tok = {}
        self._ids = {}

    # ---- sesión y reloj
    def h(self, user: str) -> dict:
        if user not in self._tok:
            r = self.c.post("/api/auth/login", json={"username": user, "password": DEMO_PASSWORD})
            assert r.status_code == 200, r.text
            self._tok[user] = {"Authorization": f"Bearer {r.json()['token']}"}
            self._ids[user] = r.json()["usuario"]["id"]
        return self._tok[user]

    def uid(self, user: str) -> int:
        self.h(user)
        return self._ids[user]

    @staticmethod
    def at(*args):
        clock.set_now(datetime(*args))

    # ---- verbos
    def get(self, user, url, **kw):
        return self.c.get(url, headers=self.h(user), **kw)

    def post(self, user, url, json=None):
        return self.c.post(url, headers=self.h(user), json=json)

    def put(self, user, url, json=None):
        return self.c.put(url, headers=self.h(user), json=json)

    def ok(self, r, code=None):
        assert r.status_code < 400 if code is None else r.status_code == code, f"{r.status_code}: {r.text}"
        return r.json()

    # ---- escenarios
    def pedido(self, producto="PT-BOB-100-NEG", kg=1000, vendedor="vendedor1", **kw):
        body = {"cliente": "Cliente sintético", "producto": producto, "medida": "1,00 m", "espesor": "6 micras",
                "color": "Negro", "cantidad_kg": kg, "fecha_solicitada": "2026-12-10",
                "fecha_comprometida": "2026-12-12", **kw}
        return self.ok(self.post(vendedor, "/api/pedidos", body))

    def orden(self, producto="PT-BOB-100-NEG", pedido_id=None):
        if pedido_id is None:
            pedido_id = self.pedido(producto=producto)["id"]
        return self.ok(self.post("jefatura1", "/api/ordenes", {
            "pedido_id": pedido_id, "producto": producto, "medida": "1,00 m", "color": "Negro", "cantidad_kg": 1000}))

    def hoja(self, fecha="2026-12-01", turno="DIA", maquina="EXT-01", responsable="jefatura1", orden_id="auto",
             lote="LB-TEST", operario="operario1"):
        if orden_id == "auto":
            orden_id = self.orden()["id"]
        body = {"fecha": fecha, "lote": lote, "turno": turno, "maquina": maquina, "orden_id": orden_id,
                "responsable_id": self.uid(responsable) if responsable else None}
        return self.ok(self.post(operario, "/api/hojas", body))

    def consumo(self, hid, articulo="PEL-NEG", kilos=1000, operario="operario1", lote_mp=None):
        return self.post(operario, f"/api/hojas/{hid}/consumos",
                         {"articulo": articulo, "kilos": kilos, "unidad": "kg", "lote_mp": lote_mp})

    def produccion(self, hid, pt=950, merma=30, desp=10, evap=5, saldo=5, producto="PT-BOB-100-NEG",
                   operario="operario1"):
        return self.post(operario, f"/api/hojas/{hid}/producciones", {
            "producto": producto, "unidad": "kg", "pt_kg": pt, "merma_kg": merma,
            "motivo_merma": "Arranque" if merma else None, "desperdicio_kg": desp, "evaporacion_kg": evap,
            "saldo_maquina_kg": saldo})

    def cerrar(self, hid, operario="operario1"):
        return self.post(operario, f"/api/hojas/{hid}/cerrar")

    def firmar(self, hid, user="jefatura1"):
        return self.post(user, f"/api/hojas/{hid}/firmar")

    def hoja_firmada(self, fecha="2026-12-01", turno="DIA", ingreso=1000, salidas=(950, 30, 10, 5, 5),
                     firmar_min=30, orden_id="auto", lote="LB-TEST", producto="PT-BOB-100-NEG", maquina="EXT-01"):
        """Hoja completa y cuadrada firmada `firmar_min` minutos después del cierre del turno."""
        y, m, d = map(int, fecha.split("-"))
        self.at(y, m, d, 8 if turno == "DIA" else 20, 0)
        h = self.hoja(fecha=fecha, turno=turno, orden_id=orden_id, lote=lote, maquina=maquina)
        self.ok(self.consumo(h["id"], kilos=ingreso))
        pt, me, de, ev, sa = salidas
        self.ok(self.produccion(h["id"], pt, me, de, ev, sa, producto=producto))
        cierre = datetime.fromisoformat(h["cierre_turno"])
        self.at(cierre.year, cierre.month, cierre.day, cierre.hour, cierre.minute)
        res = self.ok(self.cerrar(h["id"]))
        if firmar_min is not None and res["hoja"]["estado"] == "PENDIENTE_FIRMA":
            from datetime import timedelta
            t = cierre + timedelta(minutes=firmar_min)
            self.at(t.year, t.month, t.day, t.hour, t.minute)
            return self.ok(self.firmar(h["id"]))
        return res["hoja"]

    def auditoria(self, **params):
        return self.ok(self.get("admin", "/api/auditoria", params=params))


@pytest.fixture()
def api():
    Base.metadata.drop_all(db.engine)
    init_db()
    clock.set_now(datetime(2026, 12, 1, 8, 0))
    client = TestClient(app)
    yield Api(client)
    clock.set_now(None)
