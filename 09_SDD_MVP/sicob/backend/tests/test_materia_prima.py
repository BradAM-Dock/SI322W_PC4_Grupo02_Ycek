"""T-07, T-15, T-16 · Materia prima: RF-09, RF-10, RF-15, RF-27, RF-28."""


def pedido_mp(api, articulo="MP-PEBD-REC", kg=50000, origen="NACIONAL"):
    return api.ok(api.post("compras1", "/api/mp/pedidos", {"proveedor": "Proveedor sintético", "articulo": articulo,
                                                           "cantidad_kg": kg, "origen": origen}))


def ingreso(api, user="almacen1", **kw):
    body = {"articulo": "MP-PEBD-REC", "guia": "GR-1", "parte": "PI-1", "peso_kg": 1000, "lote": "L-01",
            "motivo": "Compra", "fecha_recepcion": "2026-11-30", **kw}
    return api.post(user, "/api/mp/ingresos", body)


# ---------------------------------------------------------------- RF-09
def test_rf09_nominal_ingreso_asociado_a_guia_y_lote(api):
    p = pedido_mp(api)
    m = api.ok(ingreso(api, pedido_mp_id=p["id"], guia="GR-0001-77", lote="L-REC-01", peso_kg=5000))
    assert (m["guia"], m["lote"], m["peso_kg"], m["motivo"]) == ("GR-0001-77", "L-REC-01", 5000, "Compra")
    lotes = api.ok(api.get("almacen1", "/api/mp/lotes"))
    assert lotes[0]["codigo"] == "L-REC-01"


def test_rf09_negativo_sin_motivo_r1_no_guarda(api):
    r = ingreso(api, motivo="")
    assert r.status_code == 422 and "motivo" in r.json()["detail"]
    assert api.ok(api.get("almacen1", "/api/mp/movimientos")) == []


def test_rf09_salida_por_lote_y_negativo_saldo_insuficiente(api):
    api.ok(ingreso(api, peso_kg=1000))
    api.ok(api.post("almacen1", "/api/mp/salidas", {"articulo": "MP-PEBD-REC", "peso_kg": 600, "lote": "L-01",
                                                    "parte": "PS-1", "motivo": "Entrega a peletizado"}))
    r = api.post("almacen1", "/api/mp/salidas", {"articulo": "MP-PEBD-REC", "peso_kg": 600, "lote": "L-01",
                                                 "parte": "PS-2", "motivo": "Entrega a peletizado"})
    assert r.status_code == 409 and "400,00" in r.json()["detail"]


# ---------------------------------------------------------------- RF-10
def test_rf10_nominal_conciliacion_por_lote(api):
    api.ok(ingreso(api, peso_kg=1000, lote="L-01"))
    api.ok(api.post("almacen1", "/api/mp/salidas", {"articulo": "MP-PEBD-REC", "peso_kg": 800, "lote": "L-01",
                                                    "parte": "PS-1", "motivo": "Entrega"}))
    api.at(2026, 12, 1, 8, 0)
    h = api.hoja(maquina="PEL-01", lote="LP-1")
    api.ok(api.consumo(h["id"], "MP-PEBD-REC", 780, lote_mp="L-01"))
    c = api.ok(api.get("costos1", "/api/mp/conciliacion?lote=L-01"))[0]
    assert (c["recibido_kg"], c["entregado_kg"], c["consumido_kg"]) == (1000, 800, 780)
    assert c["diferencia_entrega_consumo_kg"] == 20 and c["estado_conciliacion"] == "CONCILIADO"


def test_rf10_negativo_dato_faltante_marca_no_conciliable(api):
    api.ok(ingreso(api, peso_kg=1000, lote="L-02"))
    api.ok(api.post("almacen1", "/api/mp/salidas", {"articulo": "MP-PEBD-REC", "peso_kg": 500, "lote": "L-02",
                                                    "parte": "PS-1", "motivo": "Entrega"}))
    c = api.ok(api.get("costos1", "/api/mp/conciliacion?lote=L-02"))[0]
    assert c["estado_conciliacion"].startswith("NO CONCILIABLE")


def test_rf10_lote_cerrado_muestra_perdida_por_humedad(api):
    api.ok(ingreso(api, peso_kg=1000, lote="L-03"))
    api.ok(api.post("almacen1", "/api/mp/salidas", {"articulo": "MP-PEBD-REC", "peso_kg": 970, "lote": "L-03",
                                                    "parte": "PS-1", "motivo": "Entrega"}))
    api.ok(api.post("almacen1", "/api/mp/lotes/L-03/cerrar"))
    c = api.ok(api.get("costos1", "/api/mp/conciliacion?lote=L-03"))[0]
    assert c["cerrado"] and c["perdida_humedad_kg"] == 30


# ---------------------------------------------------------------- RF-15
def test_rf15_nominal_pedido_50t_guias_30t_incompletas(api):
    p = pedido_mp(api, kg=50000)
    for i, kg in enumerate((12000, 10000, 8000)):
        api.ok(ingreso(api, pedido_mp_id=p["id"], guia=f"GR-{i}", peso_kg=kg, fecha_recepcion=f"2026-11-2{i}"))
    g = api.ok(api.get("contador1", f"/api/mp/pedidos/{p['id']}/guias"))
    assert g["acumulado_kg"] == 30000 and g["pendiente_kg"] == 20000
    assert g["estado_guias"] == "INCOMPLETAS" and "20 000 kg pendientes" in g["mensaje"]
    assert [x["guia"] for x in g["guias"]] == ["GR-0", "GR-1", "GR-2"]


def test_rf15_guias_completas(api):
    p = pedido_mp(api, kg=1000)
    api.ok(ingreso(api, pedido_mp_id=p["id"], peso_kg=1000))
    assert api.ok(api.get("contador1", f"/api/mp/pedidos/{p['id']}/guias"))["estado_guias"] == "COMPLETAS"


# ---------------------------------------------------------------- RF-27
def lote_imp(api, user="almacen1", **kw):
    p = pedido_mp(api, articulo="MP-PEBD-IMP", kg=24000, origen="IMPORTADO")
    body = {"codigo": "L-IMP-01", "pedido_mp_id": p["id"], "cubiculo": "C-04", "guia": "GR-88", "bruto_kg": 12000,
            "impurezas_kg": 300, "esperado_kg": 12000, "fecha_recepcion": "2026-11-30", **kw}
    return api.post(user, "/api/mp/lotes-importados", body)


def test_rf27_nominal_neto_11700_y_diferencia_para_compras(api):
    l = api.ok(lote_imp(api))
    assert l["neto_kg"] == 11700 and l["diferencia_kg"] == -300 and l["estado"] == "CON_DIFERENCIA"
    avisos = api.ok(api.get("compras1", "/api/avisos"))
    assert avisos[0]["tipo"] == "LOTE_CON_DIFERENCIA" and "L-IMP-01" in avisos[0]["mensaje"]


def test_rf27_decision_de_compras_es_humana(api):
    api.ok(lote_imp(api))
    assert api.post("almacen1", "/api/compras/lotes/L-IMP-01/decision",
                    {"decision": "NOTA_CREDITO"}).status_code == 403
    l = api.ok(api.post("compras1", "/api/compras/lotes/L-IMP-01/decision",
                        {"decision": "NOTA_CREDITO", "nota": "Se solicita NC por 300 kg"}))
    assert l["estado"] == "CERRADO" and l["decision_compras"] == "NOTA_CREDITO"


def test_rf27_negativo_impurezas_mayores_al_bruto(api):
    assert lote_imp(api, impurezas_kg=13000).status_code == 422


def test_rf27_sin_diferencia_no_marca(api):
    l = api.ok(lote_imp(api, bruto_kg=12300, impurezas_kg=300))
    assert l["estado"] == "NETO_REGISTRADO" and l["diferencia_kg"] == 0


# ---------------------------------------------------------------- RF-28
def test_rf28_nominal_suplente_autorizado_registra_con_ambas_fechas(api):
    api.ok(api.post("gerente", "/api/suplentes", {"usuario_id": api.uid("operario2"), "desde": "2026-11-30",
                                                  "hasta": "2026-12-10"}))
    api.at(2026, 12, 3, 9, 15)
    m = api.ok(ingreso(api, user="operario2", fecha_recepcion="2026-12-01"))
    assert m["por_suplente"] is True and m["registrado_por"] == "Operario turno noche"
    assert m["fecha_recepcion"] == "2026-12-01" and m["registrado_en"] == "2026-12-03 09:15"


def test_rf28_negativo_no_autorizado_rechazado_y_registrado(api):
    r = ingreso(api, user="vendedor1")
    assert r.status_code == 403
    den = api.auditoria(resultado="DENEGADO")[0]
    assert den["usuario"] == "vendedor1" and den["entidad"] == "movimiento_mp"


def test_rf28_negativo_designacion_vencida(api):
    api.ok(api.post("gerente", "/api/suplentes", {"usuario_id": api.uid("operario2"), "desde": "2026-11-01",
                                                  "hasta": "2026-11-15"}))
    assert ingreso(api, user="operario2").status_code == 403


def test_rf28_negativo_solo_la_gerencia_designa(api):
    r = api.post("almacen1", "/api/suplentes", {"usuario_id": api.uid("operario2"), "desde": "2026-11-30",
                                                "hasta": "2026-12-10"})
    assert r.status_code == 403
