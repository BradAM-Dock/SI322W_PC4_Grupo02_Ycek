"""Requisitos no funcionales verificables en el MVP: RNF-S-01, RNF-S-02, RNF-S-03, RNF-I-01, RNF-O-01, RNF-P-01."""
import json
import statistics
import time
from pathlib import Path


# ---------------------------------------------------------------- autenticación
def test_auth_credenciales_invalidas_rechazadas_y_registradas(api):
    r = api.c.post("/api/auth/login", json={"username": "almacen1", "password": "otra"})
    assert r.status_code == 401
    den = api.auditoria(resultado="DENEGADO")[0]
    assert den["accion"] == "iniciar sesión"


def test_auth_sin_token_401(api):
    assert api.c.get("/api/hojas").status_code == 401
    assert api.c.get("/api/hojas", headers={"Authorization": "Bearer inventado"}).status_code == 401


def test_auth_password_no_se_guarda_en_claro(api):
    from app import db
    from app.models import Usuario
    with db.SessionLocal() as s:
        u = s.query(Usuario).filter_by(username="admin").one()
        assert u.password_hash.startswith("pbkdf2_sha256$") and "Sicob2026!" not in u.password_hash


# ---------------------------------------------------------------- RNF-S-01
def test_rnf_s01_matriz_de_acciones_sensibles_por_rol(api):
    """Cada acción sensible: el rol autorizado la ejecuta; un rol no autorizado recibe 403 y queda auditado."""
    h = api.hoja_firmada(firmar_min=None)
    casos = [
        ("vendedor1", "post", f"/api/hojas/{h['id']}/firmar", None),
        ("operario1", "post", "/api/costos/consolidados", {"desde": "2026-12-01", "hasta": "2026-12-01"}),
        ("almacen1", "post", "/api/calidad/no-conformes", {"lote": "x", "producto": "PT-BOB-100-NEG", "kilos": 1,
                                                           "motivo": "x"}),
        ("costos1", "post", "/api/despachos", {"pedido_id": 1, "guia": "g", "parte_salida": "p", "kilos": 1}),
        ("operario1", "post", "/api/suplentes", {"usuario_id": 1, "desde": "2026-12-01", "hasta": "2026-12-02"}),
        ("gerente", "post", "/api/usuarios", {"username": "nuevo", "alias": "Nuevo", "rol": "OPERARIO",
                                              "password": "12345678"}),
        ("operario1", "get", "/api/auditoria", None),
    ]
    for user, verb, url, body in casos:
        r = api.post(user, url, body) if verb == "post" else api.get(user, url)
        assert r.status_code == 403, (user, url, r.text)
    assert len(api.auditoria(resultado="DENEGADO")) == len(casos)


# ---------------------------------------------------------------- RNF-S-02
def test_rnf_s02_modificacion_guarda_usuario_fecha_y_valor_anterior(api):
    h = api.hoja()
    hoja = api.ok(api.consumo(h["id"], "PEL-NEG", 500))
    cid = hoja["consumos"][0]["id"]
    api.at(2026, 12, 1, 9, 45)
    api.ok(api.put("operario1", f"/api/hojas/{h['id']}/consumos/{cid}",
                   {"articulo": "PEL-NEG", "kilos": 520, "unidad": "kg"}))
    a = next(x for x in api.auditoria(entidad="hoja") if x["accion"] == "corregir consumo")
    assert a["usuario"] == "operario1" and a["fecha"] == "2026-12-01 09:45"
    assert json.loads(a["valor_anterior"])["kilos"] == 500 and json.loads(a["valor_nuevo"])["kilos"] == 520


def test_rnf_s02_firma_y_anulacion_quedan_auditadas(api):
    h = api.hoja_firmada()
    h2 = api.hoja(lote="OTRA")
    api.ok(api.post("jefatura1", f"/api/hojas/{h2['id']}/anular", {"motivo": "Error de digitación"}))
    acciones = {a["accion"] for a in api.auditoria(entidad="hoja")}
    assert {"firmar V°B°", "anular hoja", "crear hoja", "cerrar hoja"} <= acciones
    assert h["codigo"]


# ---------------------------------------------------------------- RNF-S-03
def test_rnf_s03_reportes_solo_muestran_alias_de_rol(api):
    api.hoja_firmada(firmar_min=None)
    c = api.ok(api.get("costos1", "/api/costos/consolidado?desde=2026-12-01&hasta=2026-12-01"))
    texto = json.dumps(c, ensure_ascii=False) + json.dumps(api.ok(api.get("costos1", "/api/hojas")), ensure_ascii=False)
    assert "password" not in texto and "pbkdf2" not in texto
    assert "Responsable de turno día" in texto  # solo alias de rol (RES-03)


# ---------------------------------------------------------------- RNF-I-01
def test_rnf_i01_conserva_identificadores_en_registros_relacionados(api):
    h = api.hoja_firmada(lote="LB-777")
    r = api.ok(api.post("almacen1", "/api/apt/recepciones", {"hoja_id": h["id"], "kilos_recibidos": 950}))
    api.ok(api.post("almacen1", f"/api/apt/recepciones/{r['id']}/confirmar", {"kilos_verificados": 950}))
    k = api.ok(api.get("almacen1", "/api/kardex?almacen=APT"))[0]
    assert r["lote"] == "LB-777" and k["lote"] == "LB-777" and h["codigo"] in k["referencia"]


def test_rnf_i01_rechaza_texto_en_cantidades_y_fechas_invalidas(api):
    r = api.post("vendedor1", "/api/pedidos", {"cliente": "X", "producto": "PT-BOB-100-NEG", "medida": "1", "espesor": "1",
                                               "color": "N", "cantidad_kg": "mucho", "fecha_solicitada": "31/12/2026",
                                               "fecha_comprometida": "2026-12-31"})
    campos = {c["campo"] for c in r.json()["campos"]}
    assert r.status_code == 422 and {"cantidad_kg", "fecha_solicitada"} <= campos


# ---------------------------------------------------------------- RNF-O-01
def test_rnf_o01_el_sistema_no_firma_ni_decide_por_las_personas(api):
    h = api.hoja_firmada(firmar_min=None)
    api.at(2026, 12, 3, 8, 0)
    api.ok(api.get("jefatura1", "/api/avisos"))
    assert api.ok(api.get("jefatura1", f"/api/hojas/{h['id']}"))["estado"] == "PENDIENTE_FIRMA"


# ---------------------------------------------------------------- RNF-P-01 (medición ilustrativa)
def test_rnf_p01_tiempo_de_guardado_de_registro(api):
    h = api.hoja()
    tiempos = []
    for _ in range(50):
        t0 = time.perf_counter()
        api.ok(api.consumo(h["id"], "PEL-NEG", 10))
        tiempos.append(time.perf_counter() - t0)
    p95 = statistics.quantiles(tiempos, n=20)[18]
    out = Path(__file__).resolve().parents[1] / "test-results" / "rnf_p01.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"muestras": len(tiempos), "p95_s": round(p95, 4),
                               "media_s": round(statistics.mean(tiempos), 4)}))
    # Meta candidata de la ERS: p95 <= 3 s. Aquí se mide con UN usuario en entorno local;
    # la prueba de carga con 15 usuarios concurrentes en la red de planta NO se ejecuta en el MVP.
    assert p95 <= 3.0


# ---------------------------------------------------------------- RNF-M-01 (parámetros configurables)
def test_rnf_m01_plazo_r7_configurable_por_gerencia_y_auditado(api):
    assert api.put("costos1", "/api/parametros/plazo_parte_min", {"valor": "90"}).status_code == 403
    api.ok(api.put("gerente", "/api/parametros/plazo_parte_min", {"valor": "90"}))
    assert api.hoja_firmada(firmar_min=70)["plazo"] == "A_TIEMPO"  # con 60 min sería FUERA_DE_PLAZO
    a = next(x for x in api.auditoria(entidad="parametro") if x["accion"] == "cambiar parámetro")
    assert a["usuario"] == "gerente" and a["valor_anterior"] == "60" and a["valor_nuevo"] == "90"


# ---------------------------------------------------------------- ADP-01 (catálogo ampliable)
def test_adp01_nueva_maquina_y_articulo_por_configuracion(api):
    assert api.post("operario1", "/api/maquinas", {"codigo": "EXT-04", "descripcion": "Extrusora 4",
                                                   "etapa": "BOBINAS"}).status_code == 403
    api.ok(api.post("admin", "/api/maquinas", {"codigo": "EXT-04", "descripcion": "Extrusora 4", "etapa": "BOBINAS"}))
    api.ok(api.post("admin", "/api/articulos", {"codigo": "PT-BOB-120-NEG", "descripcion": "Bobina 1,20 m negra",
                                                "tipo": "PT", "cuenta": "211"}))
    h = api.hoja(maquina="EXT-04")
    assert h["etapa"] == "BOBINAS"
    assert api.produccion(h["id"], producto="PT-BOB-120-NEG").status_code == 201
