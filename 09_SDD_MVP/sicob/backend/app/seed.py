"""Datos SINTÉTICOS del SICOB.

- `init_db()`: crea las tablas y, si la base está vacía, carga usuarios de demostración (solo alias de rol,
  RES-03), catálogo de artículos y máquinas. Los códigos y cuentas son ilustrativos, no los de la empresa.
- `python -m app.seed --demo`: además genera un escenario de operación (pedidos, órdenes, hojas en distintos
  estados, lotes de MP, despacho, calidad) ejecutando las mismas reglas del sistema a través de la API.
"""
import argparse
from datetime import date, datetime, timedelta

from sqlalchemy import select

from . import clock, db
from .db import Base
from .models import Articulo, Maquina, Usuario
from .security import hash_password

DEMO_PASSWORD = "Sicob2026!"

USUARIOS = [
    ("operario1", "Operario turno día", "OPERARIO"),
    ("operario2", "Operario turno noche", "OPERARIO"),
    ("jefatura1", "Responsable de turno día", "JEFATURA_PLANTA"),
    ("jefatura2", "Responsable de turno noche", "JEFATURA_PLANTA"),
    ("jefeplanta", "Jefe de Planta", "JEFE_PLANTA"),
    ("almacen1", "Jefe de Almacén", "ALMACEN"),
    ("almacen2", "Asistente de Almacén", "ALMACEN"),
    ("pelet1", "Asistente Almacén Peletizado", "ALMACEN_PELETIZADO"),
    ("vendedor1", "Vendedor A", "VENDEDOR"),
    ("vendedor2", "Vendedor B", "VENDEDOR"),
    ("costos1", "Analista de Costos", "COSTOS"),
    ("contador1", "Contador", "CONTADOR"),
    ("compras1", "Compras e Importaciones", "COMPRAS"),
    ("gerente", "Gerente General", "GERENTE"),
    ("admin", "Administrador del sistema", "ADMIN"),
]

# Cuentas de existencias ILUSTRATIVAS (PCGE), por confirmar con Contabilidad (Q-25).
ARTICULOS = [
    ("MP-PEBD-REC", "Scrap PEBD reciclado nacional", "MP", "241"),
    ("MP-PEBD-VIR", "Resina PEBD virgen", "MP", "241"),
    ("MP-PEBD-IMP", "Scrap PEBD importado", "MP", "241"),
    ("PIG-NEG", "Masterbatch negro", "PIGMENTO", "252"),
    ("PIG-AZU", "Masterbatch azul", "PIGMENTO", "252"),
    ("PEL-NEG", "Peletizado negro", "PELETIZADO", "231"),
    ("PEL-NAT", "Peletizado natural", "PELETIZADO", "231"),
    ("PT-BOB-100-NEG", "Bobina 1,00 m negra", "PT", "211"),
    ("PT-BOB-115-NEG", "Bobina 1,15 m negra", "PT", "211"),
    ("PT-BOB-100-AZU", "Bobina 1,00 m azul", "PT", "211"),
    ("SCR-INT", "Scrap interno para reciclaje (R10)", "SCRAP", "221"),
]

MAQUINAS = [
    ("PEL-01", "Peletizadora 1", "PELETIZADO"),
    ("PEL-02", "Peletizadora 2", "PELETIZADO"),
    ("EXT-01", "Extrusora 1", "BOBINAS"),
    ("EXT-02", "Extrusora 2", "BOBINAS"),
    ("EXT-03", "Extrusora 3", "BOBINAS"),
]


def init_db(engine=None, password: str = DEMO_PASSWORD):
    from . import models  # noqa: F401  (registra las tablas)
    Base.metadata.create_all(engine or db.engine)
    with db.SessionLocal() as s:
        if s.scalar(select(Usuario).limit(1)) is not None:
            return
        hashed = hash_password(password)  # contraseña única de demostración: se cambia al instalar
        for u, a, r in USUARIOS:
            s.add(Usuario(username=u, alias=a, rol=r, password_hash=hashed))
        for c, d, t, cta in ARTICULOS:
            s.add(Articulo(codigo=c, descripcion=d, tipo=t, cuenta=cta))
        for c, d, e in MAQUINAS:
            s.add(Maquina(codigo=c, descripcion=d, etapa=e))
        s.commit()


# ---------------------------------------------------------------------------- escenario demo
def cargar_demo():
    """Escenario sintético de la semana 30-nov al 6-dic-2026, ejecutado por la API."""
    from fastapi.testclient import TestClient

    from . import config
    from .main import app

    config.SESSION_HOURS = 24 * 365  # el escenario mueve el reloj varios días
    c = TestClient(app)
    tok = {}

    def as_(u):
        if u not in tok:
            r = c.post("/api/auth/login", json={"username": u, "password": DEMO_PASSWORD})
            r.raise_for_status()
            tok[u] = {"Authorization": f"Bearer {r.json()['token']}"}
        return tok[u]

    def at(y, m, d, hh=0, mm=0):
        clock.set_now(datetime(y, m, d, hh, mm))

    def ok(r):
        if r.status_code >= 400:
            raise RuntimeError(f"{r.request.method} {r.request.url}: {r.status_code} {r.text}")
        return r.json()

    ids = {u: ok(c.get("/api/auth/me", headers=as_(u)))["id"] for u in ("jefatura1", "jefatura2", "operario2")}

    # --- Compras: pedidos de materia prima
    at(2026, 11, 20, 9)
    pmp_nac = ok(c.post("/api/mp/pedidos", headers=as_("compras1"), json={
        "proveedor": "Proveedor nacional A (sintético)", "articulo": "MP-PEBD-REC", "cantidad_kg": 50000,
        "origen": "NACIONAL"}))
    pmp_imp = ok(c.post("/api/mp/pedidos", headers=as_("compras1"), json={
        "proveedor": "Proveedor exterior B (sintético)", "articulo": "MP-PEBD-IMP", "cantidad_kg": 24000,
        "origen": "IMPORTADO"}))

    # --- Almacén: ingresos con guía (RF-09) y lote importado (RF-27)
    for i, (dia, kg) in enumerate(((24, 12000), (26, 10000), (28, 8000)), start=1):
        at(2026, 11, dia, 10)
        ok(c.post("/api/mp/ingresos", headers=as_("almacen1"), json={
            "articulo": "MP-PEBD-REC", "pedido_mp_id": pmp_nac["id"], "guia": f"GR-0001-{1200 + i}",
            "parte": f"PI-{300 + i}", "peso_kg": kg, "lote": "L-REC-2611", "motivo": "Compra nacional",
            "fecha_recepcion": f"2026-11-{dia}"}))
    at(2026, 11, 27, 11)
    ok(c.post("/api/mp/ingresos", headers=as_("almacen1"), json={
        "articulo": "MP-PEBD-VIR", "guia": "GR-0007-0455", "parte": "PI-310", "peso_kg": 2500,
        "lote": "L-VIR-2611", "motivo": "Compra de resina virgen", "fecha_recepcion": "2026-11-27"}))
    ok(c.post("/api/mp/ingresos", headers=as_("almacen1"), json={
        "articulo": "PIG-NEG", "guia": "GR-0009-0101", "parte": "PI-311", "peso_kg": 400,
        "lote": "L-PIG-2611", "motivo": "Compra de pigmento", "fecha_recepcion": "2026-11-27"}))
    at(2026, 11, 29, 9)
    ok(c.post("/api/mp/lotes-importados", headers=as_("almacen1"), json={
        "codigo": "L-IMP-01", "pedido_mp_id": pmp_imp["id"], "cubiculo": "C-04", "guia": "GR-0012-0088",
        "bruto_kg": 12000, "impurezas_kg": 300, "esperado_kg": 12000, "fecha_recepcion": "2026-11-29"}))

    # --- Gerencia designa un suplente para ingresos (RF-28, DEC-07) y este registra uno
    ok(c.post("/api/suplentes", headers=as_("gerente"), json={
        "usuario_id": ids["operario2"], "desde": "2026-11-29", "hasta": "2026-12-15"}))
    at(2026, 12, 2, 8, 30)
    ok(c.post("/api/mp/ingresos", headers=as_("operario2"), json={
        "articulo": "PIG-AZU", "guia": "GR-0009-0117", "parte": "PI-318", "peso_kg": 150,
        "lote": "L-PIG-2612", "motivo": "Compra de pigmento (encargado ausente)", "fecha_recepcion": "2026-11-30"}))

    # --- Salidas de MP a producción
    at(2026, 11, 30, 6, 40)
    ok(c.post("/api/mp/salidas", headers=as_("almacen1"), json={
        "articulo": "MP-PEBD-REC", "peso_kg": 6000, "lote": "L-REC-2611", "parte": "PS-501",
        "motivo": "Entrega a peletizado"}))
    ok(c.post("/api/mp/salidas", headers=as_("almacen1"), json={
        "articulo": "PIG-NEG", "peso_kg": 120, "lote": "L-PIG-2611", "parte": "PS-502",
        "motivo": "Entrega a extrusión"}))

    # --- Ventas: pedidos y órdenes de trabajo
    at(2026, 11, 28, 10)
    p1 = ok(c.post("/api/pedidos", headers=as_("vendedor1"), json={
        "cliente": "Cliente agrícola 01", "producto": "PT-BOB-100-NEG", "medida": "1,00 m", "espesor": "6 micras",
        "color": "Negro", "cantidad_kg": 1500, "fecha_solicitada": "2026-12-03", "fecha_comprometida": "2026-12-04"}))
    p2 = ok(c.post("/api/pedidos", headers=as_("vendedor2"), json={
        "cliente": "Cliente construcción 02", "producto": "PT-BOB-115-NEG", "medida": "1,15 m",
        "espesor": "8 micras", "color": "Negro", "cantidad_kg": 2000, "fecha_solicitada": "2026-12-09",
        "fecha_comprometida": "2026-12-10"}))
    ok(c.post("/api/pedidos", headers=as_("vendedor1"), json={
        "cliente": "Cliente minero 03", "producto": "PT-BOB-100-AZU", "medida": "1,00 m", "espesor": "6 micras",
        "color": "Azul", "cantidad_kg": 800, "fecha_solicitada": "2026-12-12", "fecha_comprometida": "2026-12-14"}))
    at(2026, 11, 28, 15)
    ot1 = ok(c.post("/api/ordenes", headers=as_("jefatura1"), json={
        "pedido_id": p1["id"], "producto": "PT-BOB-100-NEG", "medida": "1,00 m", "color": "Negro",
        "cantidad_kg": 1500, "resina_virgen": False}))
    ot2 = ok(c.post("/api/ordenes", headers=as_("jefatura1"), json={
        "pedido_id": p2["id"], "producto": "PT-BOB-115-NEG", "medida": "1,15 m", "color": "Negro",
        "cantidad_kg": 2000, "resina_virgen": True}))
    ot3 = ok(c.post("/api/ordenes", headers=as_("gerente"), json={
        "para_stock": True, "decision_gerencia": "Producir peletizado negro para stock (indicación verbal del 28-nov)",
        "producto": "PEL-NEG", "medida": "-", "color": "Negro", "cantidad_kg": 3000}))

    # --- Hojas de producción (RF-01..RF-05, RF-24)
    def hoja(dia, turno, maq, ot, lote, resp, consumos, prods, cerrar_a=None, firmar_a=None, operario="operario1"):
        at(2026, *dia, 7 if turno == "DIA" else 19, 15)
        h = ok(c.post("/api/hojas", headers=as_(operario), json={
            "fecha": f"2026-{dia[0]:02d}-{dia[1]:02d}", "lote": lote, "turno": turno, "maquina": maq,
            "orden_id": ot, "responsable_id": ids[resp] if resp else None}))
        for art, kg, lmp in consumos:
            ok(c.post(f"/api/hojas/{h['id']}/consumos", headers=as_(operario),
                      json={"articulo": art, "kilos": kg, "unidad": "kg", "lote_mp": lmp}))
        for pr in prods:
            ok(c.post(f"/api/hojas/{h['id']}/producciones", headers=as_(operario), json={"unidad": "kg", **pr}))
        if cerrar_a:
            at(*cerrar_a)
            ok(c.post(f"/api/hojas/{h['id']}/cerrar", headers=as_(operario)))
        if firmar_a:
            at(*firmar_a)
            ok(c.post(f"/api/hojas/{h['id']}/firmar", headers=as_(resp)))
        return h

    # Peletizado (stock) — cuadrada y firmada a tiempo
    hoja((11, 30), "DIA", "PEL-01", ot3["id"], "LP-3011-A", "jefatura1",
         [("MP-PEBD-REC", 3000, "L-REC-2611"), ("PIG-NEG", 30, "L-PIG-2611")],
         [{"producto": "PEL-NEG", "pt_kg": 2820, "merma_kg": 120, "motivo_merma": "Impurezas en el scrap",
           "desperdicio_kg": 40, "evaporacion_kg": 35, "saldo_maquina_kg": 15}],
         cerrar_a=(2026, 11, 30, 19, 10), firmar_a=(2026, 11, 30, 19, 40))
    # Peletizado — firmada fuera de plazo
    hoja((11, 30), "NOCHE", "PEL-02", ot3["id"], "LP-3011-B", "jefatura2",
         [("MP-PEBD-REC", 3000, "L-REC-2611")],
         [{"producto": "PEL-NEG", "pt_kg": 2790, "merma_kg": 150, "motivo_merma": "Humedad",
           "desperdicio_kg": 30, "evaporacion_kg": 30, "saldo_maquina_kg": 0}],
         cerrar_a=(2026, 12, 1, 7, 20), firmar_a=(2026, 12, 1, 9, 5), operario="operario2")
    # Bobinas (pedido 1) — dos hojas firmadas a tiempo
    h3 = hoja((12, 1), "DIA", "EXT-01", ot1["id"], "LB-0112-A", "jefatura1",
              [("PEL-NEG", 820, None), ("PIG-NEG", 20, "L-PIG-2611")],
              [{"producto": "PT-BOB-100-NEG", "pt_kg": 790, "merma_kg": 30, "motivo_merma": "Arranque de máquina",
                "desperdicio_kg": 12, "evaporacion_kg": 5, "saldo_maquina_kg": 3}],
              cerrar_a=(2026, 12, 1, 19, 5), firmar_a=(2026, 12, 1, 19, 50))
    h4 = hoja((12, 1), "NOCHE", "EXT-01", ot1["id"], "LB-0112-B", "jefatura2",
              [("PEL-NEG", 780, None), ("PIG-NEG", 20, "L-PIG-2611")],
              [{"producto": "PT-BOB-100-NEG", "pt_kg": 760, "merma_kg": 25, "motivo_merma": "Cambio de rollo",
                "desperdicio_kg": 8, "evaporacion_kg": 4, "saldo_maquina_kg": 3}],
              cerrar_a=(2026, 12, 2, 7, 15), firmar_a=(2026, 12, 2, 7, 55), operario="operario2")
    # Bobinas (pedido 2) — NO_CUADRA (diferencia 45 kg)
    hoja((12, 2), "DIA", "EXT-02", ot2["id"], "LB-0212-A", "jefatura1",
         [("PEL-NEG", 900, None), ("MP-PEBD-VIR", 100, "L-VIR-2611")],
         [{"producto": "PT-BOB-115-NEG", "pt_kg": 900, "merma_kg": 30, "motivo_merma": "Calibración",
           "desperdicio_kg": 15, "evaporacion_kg": 5, "saldo_maquina_kg": 5}],
         cerrar_a=(2026, 12, 2, 19, 20))
    # Bobinas — INCOMPLETO (sin responsable)
    hoja((12, 3), "DIA", "EXT-03", ot2["id"], "LB-0312-A", None,
         [("PEL-NEG", 600, None)],
         [{"producto": "PT-BOB-115-NEG", "pt_kg": 570, "merma_kg": 20, "motivo_merma": "Corte",
           "desperdicio_kg": 6, "evaporacion_kg": 3, "saldo_maquina_kg": 1}],
         cerrar_a=(2026, 12, 3, 19, 30))
    # Bobinas — cuadrada, pendiente de firma (recepción en APT pendiente de parte)
    h7 = hoja((12, 4), "DIA", "EXT-02", ot2["id"], "LB-0412-A", "jefatura1",
              [("PEL-NEG", 700, None), ("MP-PEBD-VIR", 50, "L-VIR-2611")],
              [{"producto": "PT-BOB-115-NEG", "pt_kg": 715, "merma_kg": 20, "motivo_merma": "Ajuste de espesor",
                "desperdicio_kg": 8, "evaporacion_kg": 4, "saldo_maquina_kg": 3}],
              cerrar_a=(2026, 12, 4, 19, 10))
    # Borrador del día
    hoja((12, 5), "DIA", "EXT-01", ot1["id"], "LB-0512-A", "jefatura1",
         [("PEL-NEG", 400, None)], [])

    # --- Almacén de peletizado (RF-25)
    at(2026, 12, 1, 8)
    ok(c.post("/api/peletizado/movimientos", headers=as_("pelet1"), json={
        "tipo": "INGRESO", "articulo": "PEL-NEG", "kilos": 5610, "parte": "PP-101", "origen": "Planta de peletizado",
        "lote": "LP-3011"}))
    ok(c.post("/api/peletizado/movimientos", headers=as_("pelet1"), json={
        "tipo": "SALIDA", "articulo": "PEL-NEG", "kilos": 3700, "parte": "PP-102", "origen": "Entrega a extrusión"}))

    # --- APT: recepción y confirmación (RF-07, RF-08)
    at(2026, 12, 2, 8, 30)
    r3 = ok(c.post("/api/apt/recepciones", headers=as_("almacen1"), json={"hoja_id": h3["id"], "kilos_recibidos": 790}))
    ok(c.post(f"/api/apt/recepciones/{r3['id']}/confirmar", headers=as_("almacen1"), json={"kilos_verificados": 788}))
    r4 = ok(c.post("/api/apt/recepciones", headers=as_("almacen1"), json={"hoja_id": h4["id"], "kilos_recibidos": 760}))
    ok(c.post(f"/api/apt/recepciones/{r4['id']}/confirmar", headers=as_("almacen1"), json={"kilos_verificados": 760}))
    at(2026, 12, 5, 8)
    ok(c.post("/api/apt/recepciones", headers=as_("almacen2"), json={"hoja_id": h7["id"], "kilos_recibidos": 715}))

    # --- Calidad (RF-16, RF-17, RF-26)
    at(2026, 12, 2, 7, 45)
    cal = ok(c.post("/api/calidad/calibraciones", headers=as_("jefeplanta"), json={
        "orden_id": ot2["id"], "maquina": "EXT-02", "lote": "LB-0212-A", "medida_anterior": "1,00 m",
        "medida_calibrada": "1,15 m", "kilos_prueba": 60, "resultado": "NO_CONFORME"}))
    ok(c.post("/api/calidad/reingresos", headers=as_("jefeplanta"), json={
        "origen": "CALIBRACION", "origen_id": cal["id"], "orden_id": ot2["id"], "lote_origen": "LB-0212-A",
        "kilos": 60}))
    at(2026, 12, 3, 9)
    ok(c.post("/api/calidad/no-conformes", headers=as_("jefeplanta"), json={
        "lote": "LB-0112-A", "orden_id": ot1["id"], "producto": "PT-BOB-100-NEG", "kilos": 28,
        "motivo": "Bobina con espesor irregular"}))

    # --- Despacho y entrega (RF-22, RF-23)
    at(2026, 12, 4, 10)
    ok(c.post("/api/despachos", headers=as_("almacen1"), json={
        "pedido_id": p1["id"], "guia": "GR-0001-3301", "parte_salida": "PSV-77", "kilos": 1500}))
    at(2026, 12, 5, 16)
    ok(c.post(f"/api/pedidos/{p1['id']}/entrega", headers=as_("vendedor1"), json={"fecha_entrega_real": "2026-12-05"}))

    # --- Conteo físico (RF-11)
    at(2026, 12, 5, 17)
    ok(c.post("/api/inventario/conteos", headers=as_("almacen1"), json={
        "almacen": "MP", "articulo": "MP-PEBD-REC", "conteo_kg": 23880}))

    # --- Intento no autorizado (queda en auditoría, RNF-S-01)
    c.post("/api/mp/ingresos", headers=as_("vendedor1"), json={
        "articulo": "PIG-NEG", "guia": "X", "parte": "X", "peso_kg": 1, "lote": "X", "motivo": "X",
        "fecha_recepcion": "2026-12-05"})
    clock.set_now(None)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Carga datos sintéticos del SICOB")
    ap.add_argument("--demo", action="store_true", help="genera además el escenario de demostración")
    args = ap.parse_args()
    init_db()
    if args.demo:
        cargar_demo()
        print("Escenario de demostración cargado.")
    print(f"Base lista. Usuarios de demostración con contraseña: {DEMO_PASSWORD}")
