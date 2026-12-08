"""T-05, T-06, T-10 · Almacén: RF-07, RF-08, RF-11, RF-20 (disponible) y RF-25."""


def kardex_apt(api, producto="PT-BOB-100-NEG"):
    return next((s["saldo_kg"] for s in api.ok(api.get("almacen1", "/api/kardex/saldos?almacen=APT"))
                 if s["articulo"] == producto), 0.0)


# ---------------------------------------------------------------- RF-07
def test_rf07_nominal_recepcion_sin_firma_queda_pendiente_de_parte(api):
    h = api.hoja_firmada(firmar_min=None)  # cuadrada, sin V°B°
    r = api.ok(api.post("almacen1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": 950}))
    assert r["estado"] == "RECIBIDO_PENDIENTE_DE_PARTE"
    disp = api.ok(api.get("vendedor1", "/api/disponibilidad?producto=PT-BOB-100-NEG"))[0]
    assert disp["disponible_kg"] == 0 and disp["pendiente_de_parte_kg"] == 950


def test_rf07_negativo_rol_no_autorizado(api):
    h = api.hoja_firmada(firmar_min=None)
    r = api.post("vendedor1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": 950})
    assert r.status_code == 403


def test_rf07_firma_posterior_habilita_confirmacion(api):
    h = api.hoja_firmada(firmar_min=None)
    r = api.ok(api.post("almacen1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": 950}))
    api.ok(api.firmar(h["id"]))
    rec = api.ok(api.get("almacen1", "/api/apt/recepciones"))[0]
    assert rec["id"] == r["id"] and rec["estado"] == "RECIBIDO"


# ---------------------------------------------------------------- RF-08
def test_rf08_nominal_confirma_kilos_verificados_y_actualiza_kardex(api):
    h = api.hoja_firmada()
    r = api.ok(api.post("almacen1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": 950}))
    rc = api.ok(api.post("almacen1", f"/api/apt/recepciones/{r['id']}/confirmar", {"kilos_verificados": 946}))
    assert rc["estado"] == "DISPONIBLE" and rc["diferencia_kg"] == -4
    assert kardex_apt(api) == 946
    mov = api.ok(api.get("almacen1", "/api/kardex?almacen=APT"))[0]
    assert mov["articulo"] == "PT-BOB-100-NEG" and mov["cuenta"] == "211"


def test_rf08_negativo_sin_firma_no_permite_confirmar(api):
    h = api.hoja_firmada(firmar_min=None)
    r = api.ok(api.post("almacen1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": 950}))
    rc = api.post("almacen1", f"/api/apt/recepciones/{r['id']}/confirmar", {"kilos_verificados": 950})
    assert rc.status_code == 409 and "V°B°" in rc.json()["detail"]
    assert kardex_apt(api) == 0


def test_rf08_negativo_no_confirma_dos_veces(api):
    h = api.hoja_firmada()
    r = api.ok(api.post("almacen1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": 950}))
    api.ok(api.post("almacen1", f"/api/apt/recepciones/{r['id']}/confirmar", {"kilos_verificados": 950}))
    assert api.post("almacen1", f"/api/apt/recepciones/{r['id']}/confirmar",
                    {"kilos_verificados": 950}).status_code == 409
    assert kardex_apt(api) == 950


# ---------------------------------------------------------------- RF-11
def test_rf11_nominal_conteo_96_frente_a_saldo_100(api):
    h = api.hoja_firmada(ingreso=105, salidas=(100, 3, 1, 1, 0))
    r = api.ok(api.post("almacen1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": 100}))
    api.ok(api.post("almacen1", f"/api/apt/recepciones/{r['id']}/confirmar", {"kilos_verificados": 100}))
    c = api.ok(api.post("almacen1", "/api/inventario/conteos",
                        {"almacen": "APT", "articulo": "PT-BOB-100-NEG", "conteo_kg": 96}))
    assert c["saldo_kardex_kg"] == 100 and c["diferencia_kg"] == -4
    assert c["responsable"] == "Jefe de Almacén" and c["fecha"]


def test_rf11_negativo_conteo_por_rol_no_autorizado(api):
    r = api.post("operario1", "/api/inventario/conteos", {"almacen": "APT", "articulo": "PT-BOB-100-NEG",
                                                          "conteo_kg": 1})
    assert r.status_code == 403


# ---------------------------------------------------------------- RF-25
def test_rf25_nominal_ingreso_salida_y_saldo_por_tipo(api):
    api.ok(api.post("pelet1", "/api/peletizado/movimientos", {
        "tipo": "INGRESO", "articulo": "PEL-NEG", "kilos": 500, "parte": "PP-1", "origen": "Planta de peletizado"}))
    m = api.ok(api.post("pelet1", "/api/peletizado/movimientos", {
        "tipo": "SALIDA", "articulo": "PEL-NEG", "kilos": 200, "parte": "PP-2", "origen": "Entrega a extrusión"}))
    assert m["saldo_kg"] == 300
    saldos = {s["articulo"]: s["saldo_kg"] for s in api.ok(api.get("jefatura1", "/api/peletizado/saldos"))}
    assert saldos == {"PEL-NAT": 0, "PEL-NEG": 300}


def test_rf25_negativo_salida_mayor_al_saldo(api):
    api.ok(api.post("pelet1", "/api/peletizado/movimientos", {
        "tipo": "INGRESO", "articulo": "PEL-NEG", "kilos": 300, "parte": "PP-1", "origen": "Planta"}))
    r = api.post("pelet1", "/api/peletizado/movimientos", {
        "tipo": "SALIDA", "articulo": "PEL-NEG", "kilos": 500, "parte": "PP-2", "origen": "Extrusión"})
    assert r.status_code == 409 and "300,00" in r.json()["detail"]


def test_rf25_negativo_tipo_no_peletizado(api):
    r = api.post("pelet1", "/api/peletizado/movimientos", {
        "tipo": "INGRESO", "articulo": "MP-PEBD-REC", "kilos": 10, "parte": "PP-1", "origen": "x"})
    assert r.status_code == 422
