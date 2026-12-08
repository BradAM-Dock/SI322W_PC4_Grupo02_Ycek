"""T-01..T-04 · Hoja de producción: RF-01, RF-02, RF-03, RF-04, RF-05, RF-06, RF-24."""


# ---------------------------------------------------------------- RF-01
def test_rf01_nominal_registra_consumo_con_usuario_y_hora(api):
    """T-01 · Dado una hoja abierta en el turno noche, el consumo a mitad del turno se guarda con usuario y hora."""
    api.at(2026, 12, 1, 20, 0)
    h = api.hoja(turno="NOCHE", operario="operario2")
    api.at(2026, 12, 2, 1, 30)  # mitad del turno noche
    hoja = api.ok(api.consumo(h["id"], "PEL-NEG", 420.5, operario="operario2"))
    assert hoja["consumos"][0]["articulo"] == "PEL-NEG"
    assert hoja["consumos"][0]["kilos"] == 420.5
    assert hoja["consumos"][0]["registrado_en"] == "2026-12-02 01:30"
    aud = api.auditoria(entidad="hoja")
    assert any(a["accion"] == "registrar consumo" and a["usuario"] == "operario2" for a in aud)


def test_rf01_negativo_codigo_no_registrado(api):
    h = api.hoja()
    r = api.consumo(h["id"], "MP-INEXISTENTE", 100)
    assert r.status_code == 422 and "no registrado" in r.json()["detail"]


def test_rf01_negativo_kilos_negativos_o_cero(api):
    h = api.hoja()
    for kilos in (-5, 0):
        r = api.consumo(h["id"], "PEL-NEG", kilos)
        assert r.status_code == 422 and "kilos" in r.json()["detail"]


def test_rf01_negativo_sin_unidad_kg(api):
    h = api.hoja()
    r = api.post("operario1", f"/api/hojas/{h['id']}/consumos", {"articulo": "PEL-NEG", "kilos": 10})
    assert r.status_code == 422 and "unidad" in r.json()["detail"]
    r = api.post("operario1", f"/api/hojas/{h['id']}/consumos", {"articulo": "PEL-NEG", "kilos": 10, "unidad": "lb"})
    assert r.status_code == 422


# ---------------------------------------------------------------- RF-02
def test_rf02_nominal_guarda_pt_merma_desperdicio_evaporacion_saldo(api):
    h = api.hoja()
    hoja = api.ok(api.produccion(h["id"], pt=900, merma=40, desp=20, evap=8, saldo=12))
    p = hoja["producciones"][0]
    assert (p["pt_kg"], p["merma_kg"], p["desperdicio_kg"], p["evaporacion_kg"], p["saldo_maquina_kg"]) == \
        (900, 40, 20, 8, 12)
    assert p["motivo_merma"] == "Arranque"


def test_rf02_negativo_cantidad_no_numerica_indica_campo(api):
    h = api.hoja()
    r = api.post("operario1", f"/api/hojas/{h['id']}/producciones",
                 {"producto": "PT-BOB-100-NEG", "unidad": "kg", "pt_kg": "novecientos"})
    assert r.status_code == 422
    assert r.json()["campos"][0]["campo"] == "pt_kg"


def test_rf02_negativo_sin_cantidad(api):
    h = api.hoja()
    r = api.post("operario1", f"/api/hojas/{h['id']}/producciones", {"producto": "PT-BOB-100-NEG", "unidad": "kg"})
    assert r.status_code == 422 and "pt_kg" in r.json()["detail"]


def test_rf02_negativo_merma_sin_motivo(api):
    h = api.hoja()
    r = api.post("operario1", f"/api/hojas/{h['id']}/producciones",
                 {"producto": "PT-BOB-100-NEG", "unidad": "kg", "pt_kg": 900, "merma_kg": 10})
    assert r.status_code == 422 and "motivo" in r.json()["detail"]


def test_rf02_negativo_producto_de_otra_etapa(api):
    h = api.hoja(maquina="EXT-01")  # etapa BOBINAS: no admite peletizado como producto
    r = api.produccion(h["id"], producto="PEL-NEG")
    assert r.status_code == 422


# ---------------------------------------------------------------- RF-03
def test_rf03_negativo_sin_maquina_queda_incompleto(api):
    o = api.orden()
    h = api.ok(api.post("operario1", "/api/hojas", {"fecha": "2026-12-01", "lote": "L1", "turno": "DIA",
                                                     "orden_id": o["id"], "responsable_id": api.uid("jefatura1")}))
    api.ok(api.consumo(h["id"]))
    api.ok(api.produccion(h["id"]))
    res = api.ok(api.cerrar(h["id"]))
    assert res["hoja"]["estado"] == "INCOMPLETO"
    assert "máquina" in res["resultado"]["faltantes"]


def test_rf03_negativo_lista_todos_los_faltantes(api):
    h = api.ok(api.post("operario1", "/api/hojas", {"fecha": "2026-12-01", "lote": "L1"}))
    res = api.ok(api.cerrar(h["id"]))
    assert set(res["resultado"]["faltantes"]) >= {"turno", "responsable", "etapa", "máquina", "orden de trabajo"}


def test_rf03_nominal_con_todos_los_campos_pasa_a_cuadre(api):
    h = api.hoja()
    api.ok(api.consumo(h["id"], kilos=1000))
    api.ok(api.produccion(h["id"], 950, 30, 10, 5, 5))
    res = api.ok(api.cerrar(h["id"]))
    assert res["resultado"]["faltantes"] == []
    assert res["resultado"]["cuadre_ok"] is True


# ---------------------------------------------------------------- RF-24
def test_rf24_nominal_1000_ingresados_1000_salidas_cuadra(api):
    h = api.hoja()
    api.ok(api.consumo(h["id"], kilos=1000))
    api.ok(api.produccion(h["id"], 950, 30, 10, 5, 5))
    res = api.ok(api.cerrar(h["id"]))
    assert res["hoja"]["estado"] == "PENDIENTE_FIRMA" and res["resultado"]["diferencia_kg"] == 0


def test_rf24_negativo_960_salidas_tolerancia_1pct_no_cuadra(api):
    h = api.hoja()
    api.ok(api.consumo(h["id"], kilos=1000))
    api.ok(api.produccion(h["id"], 920, 25, 10, 5, 0))  # 960 kg
    res = api.ok(api.cerrar(h["id"]))
    assert res["hoja"]["estado"] == "NO_CUADRA"
    assert res["resultado"]["diferencia_kg"] == 40 and res["resultado"]["tolerancia_pct"] == 1.0


def test_rf24_tolerancia_configurada_por_costos(api):
    api.ok(api.put("costos1", "/api/parametros/tolerancia_cuadre_pct", {"valor": "5"}))
    h = api.hoja()
    api.ok(api.consumo(h["id"], kilos=1000))
    api.ok(api.produccion(h["id"], 920, 25, 10, 5, 0))
    assert api.ok(api.cerrar(h["id"]))["hoja"]["estado"] == "PENDIENTE_FIRMA"


def test_rf24_negativo_tolerancia_no_la_cambia_otro_rol(api):
    r = api.put("operario1", "/api/parametros/tolerancia_cuadre_pct", {"valor": "50"})
    assert r.status_code == 403
    assert api.auditoria(resultado="DENEGADO")[0]["usuario"] == "operario1"


def test_rf24_correccion_en_origen_tras_no_cuadra(api):
    h = api.hoja()
    api.ok(api.consumo(h["id"], kilos=1000))
    hoja = api.ok(api.produccion(h["id"], 920, 25, 10, 5, 0))
    assert api.ok(api.cerrar(h["id"]))["hoja"]["estado"] == "NO_CUADRA"
    pid = hoja["producciones"][0]["id"]
    api.ok(api.put("operario1", f"/api/hojas/{h['id']}/producciones/{pid}", {
        "producto": "PT-BOB-100-NEG", "unidad": "kg", "pt_kg": 960, "merma_kg": 25, "motivo_merma": "Arranque",
        "desperdicio_kg": 10, "evaporacion_kg": 5, "saldo_maquina_kg": 0}))
    assert api.ok(api.cerrar(h["id"]))["hoja"]["estado"] == "PENDIENTE_FIRMA"


# ---------------------------------------------------------------- RF-04
def test_rf04_nominal_firma_registra_identidad_fecha_hora(api):
    h = api.hoja_firmada(firmar_min=20)
    assert h["estado"] == "COMPLETO_FIRMADO"
    assert h["firmante"] == "Responsable de turno día"
    assert h["firmado_en"] == "2026-12-01 19:20"


def test_rf04_negativo_rol_sin_permiso_no_firma_y_queda_registrado(api):
    h = api.hoja_firmada(firmar_min=None)
    r = api.firmar(h["id"], user="operario1")
    assert r.status_code == 403
    den = api.auditoria(resultado="DENEGADO")
    assert den[0]["usuario"] == "operario1" and "firmar" in den[0]["accion"]


def test_rf04_negativo_solo_firma_el_responsable_asignado(api):
    h = api.hoja_firmada(firmar_min=None)
    assert api.firmar(h["id"], user="jefatura2").status_code == 403


def test_rf04_negativo_no_firma_hoja_que_no_cuadra(api):
    h = api.hoja_firmada(salidas=(900, 30, 10, 5, 5), firmar_min=None)
    assert h["estado"] == "NO_CUADRA"
    assert api.firmar(h["id"]).status_code == 409


def test_rf04_hoja_firmada_ya_no_se_modifica(api):
    h = api.hoja_firmada()
    assert api.consumo(h["id"], kilos=5).status_code == 409


# ---------------------------------------------------------------- RF-05
def test_rf05_nominal_h_mas_50_a_tiempo(api):
    assert api.hoja_firmada(firmar_min=50)["plazo"] == "A_TIEMPO"


def test_rf05_negativo_h_mas_70_fuera_de_plazo(api):
    assert api.hoja_firmada(firmar_min=70)["plazo"] == "FUERA_DE_PLAZO"


def test_rf05_limite_exacto_h_mas_60_a_tiempo(api):
    assert api.hoja_firmada(firmar_min=60)["plazo"] == "A_TIEMPO"


def test_rf05_turno_noche_cruza_medianoche(api):
    h = api.hoja_firmada(fecha="2026-12-01", turno="NOCHE", firmar_min=45)
    assert h["cierre_turno"] == "2026-12-02 07:00" and h["plazo"] == "A_TIEMPO"


# ---------------------------------------------------------------- RF-06
def test_rf06_nominal_aviso_a_jefatura_con_turno_responsable_y_diferencia(api):
    h = api.hoja_firmada(salidas=(900, 30, 10, 5, 5), firmar_min=None)  # NO_CUADRA, diferencia 50
    api.at(2026, 12, 1, 20, 1)  # vence el plazo R7 (19:00 + 60 min)
    avisos = api.ok(api.get("jefatura1", "/api/avisos"))
    assert len(avisos) == 1
    msg = avisos[0]["mensaje"]
    assert h["codigo"] in msg and "turno día" in msg and "Responsable de turno día" in msg and "50,00" in msg


def test_rf06_no_bloquea_ni_devuelve_la_hoja(api):
    h = api.hoja_firmada(salidas=(900, 30, 10, 5, 5), firmar_min=None)
    api.at(2026, 12, 1, 21, 0)
    api.ok(api.get("jefatura1", "/api/avisos"))
    hoja = api.ok(api.get("operario1", f"/api/hojas/{h['id']}"))
    assert hoja["estado"] == "NO_CUADRA"  # el SICOB solo avisa
    assert api.consumo(h["id"], kilos=1).status_code == 201  # sigue siendo corregible en origen


def test_rf06_negativo_sin_aviso_antes_del_plazo_y_sin_duplicados(api):
    api.hoja_firmada(salidas=(900, 30, 10, 5, 5), firmar_min=None)
    api.at(2026, 12, 1, 19, 59)
    assert api.ok(api.get("jefatura1", "/api/avisos")) == []
    api.at(2026, 12, 1, 22, 0)
    api.ok(api.get("jefatura1", "/api/avisos"))
    assert len(api.ok(api.get("jefatura1", "/api/avisos"))) == 1
    assert api.ok(api.get("operario1", "/api/avisos")) == []  # solo la Jefatura de Planta


# ---------------------------------------------------------------- anulación
def test_anular_hoja_con_motivo(api):
    h = api.hoja()
    hoja = api.ok(api.post("jefatura1", f"/api/hojas/{h['id']}/anular", {"motivo": "Duplicada por error"}))
    assert hoja["estado"] == "ANULADO"
    assert api.post("operario1", f"/api/hojas/{h['id']}/anular", {"motivo": "x"}).status_code == 403
