"""T-08, T-09, T-12, T-13, T-14 · Calidad y ventas: RF-16, RF-17, RF-26, RF-19..RF-23."""


def stock_apt(api, kilos=500, producto="PT-BOB-100-NEG", lote="LB-STOCK"):
    """Deja `kilos` disponibles en el APT pasando por hoja firmada + confirmación (RF-08)."""
    h = api.hoja_firmada(ingreso=kilos + 20, salidas=(kilos, 10, 5, 5, 0), lote=lote, producto=producto)
    r = api.ok(api.post("almacen1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": kilos}))
    api.ok(api.post("almacen1", f"/api/apt/recepciones/{r['id']}/confirmar", {"kilos_verificados": kilos}))
    return h


def disponible(api, producto="PT-BOB-100-NEG"):
    return api.ok(api.get("vendedor1", f"/api/disponibilidad?producto={producto}"))[0]


# ---------------------------------------------------------------- RF-16
def test_rf16_nominal_calibracion_vinculada_a_orden_y_maquina(api):
    o = api.orden(producto="PT-BOB-115-NEG")
    c = api.ok(api.post("jefeplanta", "/api/calidad/calibraciones", {
        "orden_id": o["id"], "maquina": "EXT-02", "lote": "LB-1", "medida_anterior": "1,00 m",
        "medida_calibrada": "1,15 m", "kilos_prueba": 600, "resultado": "CONFORME"}))
    assert c["orden"] == o["codigo"] and c["maquina"] == "EXT-02" and c["vb_por"] == "Jefe de Planta"


def test_rf16_negativo_otro_rol_no_da_conformidad(api):
    o = api.orden()
    r = api.post("jefatura1", "/api/calidad/calibraciones", {
        "orden_id": o["id"], "maquina": "EXT-02", "lote": "LB-1", "medida_calibrada": "1,15 m",
        "kilos_prueba": 600, "resultado": "CONFORME"})
    assert r.status_code == 403


# ---------------------------------------------------------------- RF-17
def test_rf17_nominal_no_conforme_excluido_del_disponible(api):
    stock_apt(api, 500, lote="LB-NC")
    assert disponible(api)["disponible_kg"] == 500
    n = api.ok(api.post("jefeplanta", "/api/calidad/no-conformes", {
        "lote": "LB-NC", "producto": "PT-BOB-100-NEG", "kilos": 30, "motivo": "Espesor irregular"}))
    assert n["en_apt"] is True and n["estado"] == "NO_CONFORME"
    assert disponible(api)["disponible_kg"] == 470


def test_rf17_negativo_sin_motivo(api):
    r = api.post("jefeplanta", "/api/calidad/no-conformes", {
        "lote": "LB-1", "producto": "PT-BOB-100-NEG", "kilos": 30, "motivo": ""})
    assert r.status_code == 422


# ---------------------------------------------------------------- RF-26
def test_rf26_nominal_reingreso_600kg_como_scrap_interno(api):
    o = api.orden()
    cal = api.ok(api.post("jefeplanta", "/api/calidad/calibraciones", {
        "orden_id": o["id"], "maquina": "EXT-01", "lote": "LB-9", "medida_calibrada": "1,15 m",
        "kilos_prueba": 600, "resultado": "NO_CONFORME"}))
    r = api.ok(api.post("jefeplanta", "/api/calidad/reingresos", {
        "origen": "CALIBRACION", "origen_id": cal["id"], "orden_id": o["id"], "lote_origen": "LB-9", "kilos": 600}))
    assert r["orden"] == o["codigo"] and r["kilos"] == 600
    mov = api.ok(api.get("almacen1", "/api/mp/movimientos"))[0]
    assert mov["articulo"] == "SCR-INT" and mov["peso_kg"] == 600 and mov["orden_id"] == o["id"]
    saldos = {s["articulo"]: s["saldo_kg"] for s in api.ok(api.get("almacen1", "/api/kardex/saldos?almacen=MP"))}
    assert saldos["SCR-INT"] == 600


def test_rf26_negativo_sin_orden_o_sin_lote(api):
    o = api.orden()
    r1 = api.post("jefeplanta", "/api/calidad/reingresos", {"origen": "NO_CONFORME", "lote_origen": "LB-1", "kilos": 10})
    r2 = api.post("jefeplanta", "/api/calidad/reingresos", {"origen": "NO_CONFORME", "orden_id": o["id"], "kilos": 10})
    assert r1.status_code == 422 and "orden" in r1.json()["detail"]
    assert r2.status_code == 422 and "lote" in r2.json()["detail"]


def test_rf26_no_reingresa_dos_veces_el_mismo_no_conforme(api):
    o = api.orden()
    n = api.ok(api.post("jefeplanta", "/api/calidad/no-conformes", {
        "lote": "LB-2", "orden_id": o["id"], "producto": "PT-BOB-100-NEG", "kilos": 30, "motivo": "Falla"}))
    body = {"origen": "NO_CONFORME", "origen_id": n["id"], "orden_id": o["id"], "lote_origen": "LB-2", "kilos": 30}
    api.ok(api.post("jefeplanta", "/api/calidad/reingresos", body))
    assert api.post("jefeplanta", "/api/calidad/reingresos", body).status_code == 409


# ---------------------------------------------------------------- RF-19
def test_rf19_nominal_pedido_con_identificador_unico(api):
    p1, p2 = api.pedido(), api.pedido()
    assert p1["codigo"] != p2["codigo"] and p1["estado"] == "REGISTRADO" and p1["vendedor"] == "Vendedor A"


def test_rf19_negativo_falta_dato_obligatorio(api):
    r = api.post("vendedor1", "/api/pedidos", {"cliente": "X", "producto": "PT-BOB-100-NEG", "cantidad_kg": 10})
    assert r.status_code == 422 and "medida" in r.json()["detail"]


def test_rf19_vendedor_ve_solo_su_cartera(api):
    api.pedido(vendedor="vendedor1")
    api.pedido(vendedor="vendedor2")
    assert len(api.ok(api.get("vendedor1", "/api/pedidos"))) == 1
    assert len(api.ok(api.get("gerente", "/api/pedidos"))) == 2


# ---------------------------------------------------------------- RF-20
def test_rf20_nominal_500_disponibles_y_100_pendientes_de_parte(api):
    stock_apt(api, 500, lote="LB-A")
    h = api.hoja_firmada(ingreso=120, salidas=(100, 10, 5, 5, 0), firmar_min=None, lote="LB-B")
    api.ok(api.post("almacen1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": 100}))
    d = disponible(api)
    assert d["disponible_kg"] == 500 and d["pendiente_de_parte_kg"] == 100


def test_rf20_sin_saldo(api):
    d = disponible(api, "PT-BOB-100-AZU")
    assert d["disponible_kg"] == 0 and d["mensaje"] == "Sin saldo disponible"


# ---------------------------------------------------------------- RF-21
def test_rf21_nominal_orden_vinculada_al_pedido(api):
    p = api.pedido()
    o = api.orden(pedido_id=p["id"])
    assert o["tipo"] == "PEDIDO" and o["pedido_id"] == p["id"]
    assert api.ok(api.get("vendedor1", "/api/pedidos"))[0]["estado"] == "EN_PRODUCCION"


def test_rf21_orden_para_stock_vinculada_a_decision_de_gerencia(api):
    o = api.ok(api.post("gerente", "/api/ordenes", {"para_stock": True, "decision_gerencia": "Stock de temporada",
                                                    "producto": "PEL-NEG", "medida": "-", "color": "Negro",
                                                    "cantidad_kg": 3000}))
    assert o["tipo"] == "STOCK"


def test_rf21_negativo_sin_pedido_ni_stock_se_rechaza(api):
    r = api.post("jefatura1", "/api/ordenes", {"producto": "PT-BOB-100-NEG", "medida": "1 m", "color": "Negro",
                                               "cantidad_kg": 100})
    assert r.status_code == 422


def test_rf21_negativo_stock_solo_por_gerencia(api):
    r = api.post("jefatura1", "/api/ordenes", {"para_stock": True, "decision_gerencia": "x", "producto": "PEL-NEG",
                                               "medida": "-", "color": "Negro", "cantidad_kg": 100})
    assert r.status_code == 403


# ---------------------------------------------------------------- RF-22 / RF-23
def test_rf22_nominal_despacho_descuenta_kardex(api):
    stock_apt(api, 1000)
    p = api.pedido(kg=600)
    d = api.ok(api.post("almacen1", "/api/despachos", {"pedido_id": p["id"], "guia": "GR-9", "parte_salida": "PSV-1",
                                                       "kilos": 600}))
    assert d["estado"] == "DESPACHADO" and d["despachado_kg"] == 600
    assert disponible(api)["disponible_kg"] == 400


def test_rf22_negativo_sin_saldo_no_permite(api):
    stock_apt(api, 100)
    p = api.pedido(kg=600)
    r = api.post("almacen1", "/api/despachos", {"pedido_id": p["id"], "guia": "GR-9", "parte_salida": "PSV-1",
                                                "kilos": 600})
    assert r.status_code == 409
    assert disponible(api)["disponible_kg"] == 100


def test_rf23_nominal_entrega_cierra_y_compara_fechas(api):
    stock_apt(api, 1000)
    p = api.pedido(kg=600)
    api.ok(api.post("almacen1", "/api/despachos", {"pedido_id": p["id"], "guia": "GR-9", "parte_salida": "PSV-1",
                                                   "kilos": 600}))
    api.at(2026, 12, 15, 10, 0)
    e = api.ok(api.post("vendedor1", f"/api/pedidos/{p['id']}/entrega", {"fecha_entrega_real": "2026-12-14"}))
    assert e["estado"] == "ENTREGADO_CERRADO" and e["dias_atraso"] == 2 and e["cumplimiento"].startswith("CON ATRASO")


def test_rf23_negativo_pedido_no_despachado(api):
    p = api.pedido()
    r = api.post("vendedor1", f"/api/pedidos/{p['id']}/entrega", {"fecha_entrega_real": "2026-12-01"})
    assert r.status_code == 409
