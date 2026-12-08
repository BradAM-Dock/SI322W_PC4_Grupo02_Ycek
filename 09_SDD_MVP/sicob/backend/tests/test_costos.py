"""T-11 · Costos: RF-12, RF-13 (IF-01) y RF-14 (KPI-01, KPI-10)."""
import csv
import io


def semana_con_10_hojas(api):
    """7 hojas firmadas y cuadradas (5 bobinas, 2 peletizado) y 3 pendientes, semana 30-nov a 6-dic-2026."""
    o = api.orden()["id"]
    for i in range(5):
        api.hoja_firmada(fecha=f"2026-12-0{i + 1}", orden_id=o, lote=f"LB-{i}")
    for i in range(2):
        api.hoja_firmada(fecha=f"2026-12-0{i + 1}", orden_id=o, lote=f"LP-{i}", maquina="PEL-01", producto="PEL-NEG")
    api.hoja_firmada(fecha="2026-12-03", orden_id=o, salidas=(900, 30, 10, 5, 5), firmar_min=None, lote="LB-X")
    api.hoja_firmada(fecha="2026-12-04", orden_id=o, firmar_min=None, lote="LB-Y")
    api.at(2026, 12, 5, 8, 0)
    api.hoja(fecha="2026-12-05", responsable=None, orden_id=o, lote="LB-Z")


def test_rf12_nominal_solo_firmadas_y_cuadradas_y_pendientes_aparte(api):
    semana_con_10_hojas(api)
    c = api.ok(api.get("costos1", "/api/costos/consolidado?desde=2026-11-30&hasta=2026-12-06"))
    assert c["total_hojas"] == 7 and len(c["pendientes"]) == 3
    etapas = {e["etapa"]: e for e in c["por_etapa"]}
    assert etapas["BOBINAS"]["hojas"] == 5 and etapas["PELETIZADO"]["hojas"] == 2
    assert {p["estado"] for p in c["pendientes"]} == {"NO_CUADRA", "PENDIENTE_FIRMA", "BORRADOR"}
    assert all({"etapa", "lote", "turno", "semana"} <= set(g) for g in c["grupos"])


def test_rf12_negativo_rol_no_autorizado(api):
    assert api.get("operario1", "/api/costos/consolidado?desde=2026-11-30&hasta=2026-12-06").status_code == 403


def test_rf12_confirmar_marca_consolidado_y_no_repite(api):
    semana_con_10_hojas(api)
    con = api.ok(api.post("costos1", "/api/costos/consolidados", {"desde": "2026-11-30", "hasta": "2026-12-06"}))
    assert con["total_hojas"] == 7
    estados = [h["estado"] for h in api.ok(api.get("costos1", "/api/hojas"))]
    assert estados.count("CONSOLIDADO") == 7
    r = api.post("costos1", "/api/costos/consolidados", {"desde": "2026-11-30", "hasta": "2026-12-06"})
    assert r.status_code == 409


def test_rf13_nominal_archivo_contasis_con_mismos_totales_y_codigo(api):
    semana_con_10_hojas(api)
    prev = api.ok(api.get("costos1", "/api/costos/consolidado?desde=2026-11-30&hasta=2026-12-06"))
    con = api.ok(api.post("costos1", "/api/costos/consolidados", {"desde": "2026-11-30", "hasta": "2026-12-06"}))
    r = api.get("costos1", f"/api/costos/consolidados/{con['id']}/archivo")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    filas = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig")), delimiter=";"))
    assert all(f["codigo_articulo"] for f in filas)
    for e in prev["por_etapa"]:
        pt = sum(float(f["kilos"]) for f in filas if f["etapa"] == e["etapa"] and f["concepto"] == "PRODUCCION_PT")
        assert round(pt, 3) == e["pt_kg"]


def test_rf13_negativo_otro_rol_no_genera_archivo(api):
    semana_con_10_hojas(api)
    con = api.ok(api.post("costos1", "/api/costos/consolidados", {"desde": "2026-11-30", "hasta": "2026-12-06"}))
    assert api.get("contador1", f"/api/costos/consolidados/{con['id']}/archivo").status_code == 403


def test_rf14_nominal_20_hojas_14_a_tiempo_16_cuadradas(api):
    o = api.orden()["id"]
    for i in range(14):
        api.hoja_firmada(fecha=f"2026-12-{(i % 9) + 1:02d}", orden_id=o, firmar_min=30, lote=f"A{i}")
    for i in range(2):
        api.hoja_firmada(fecha="2026-12-10", orden_id=o, firmar_min=90, lote=f"F{i}")
    for i in range(4):
        api.hoja_firmada(fecha="2026-12-11", orden_id=o, salidas=(900, 30, 10, 5, 5), firmar_min=None, lote=f"N{i}")
    anulada = api.hoja_firmada(fecha="2026-12-12", orden_id=o, firmar_min=None, lote="X")
    api.ok(api.post("jefatura1", f"/api/hojas/{anulada['id']}/anular", {"motivo": "Duplicada"}))
    api.at(2026, 12, 12, 8, 0)
    api.hoja(fecha="2026-12-12", orden_id=o, lote="SIN-PROD")  # turno sin producción
    k = api.ok(api.get("gerente", "/api/kpi?mes=2026-12"))
    assert k["total"]["hojas"] == 20
    assert k["total"]["kpi01_pct"] == 70.0 and k["total"]["kpi10_pct"] == 80.0
    assert k["detalle"][0]["turno"] == "DIA"


def test_rf14_negativo_vendedor_no_consulta_indicadores(api):
    assert api.get("vendedor1", "/api/kpi?mes=2026-12").status_code == 403
