"""Convierte el resultado real de pytest (junit.xml) en evidencia trazable:
test-results/matriz_pruebas.csv, test-results/resumen.json y docs/resultados_pruebas.md."""
import csv
import json
import platform
import re
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "backend" / "test-results"
sys.path.insert(0, str(ROOT / "backend"))
from app import config  # noqa: E402

RNF = {"s01": ("RNF-S-01", "T-P29", "RSW-29"), "s02": ("RNF-S-02", "T-P30", "RSW-30"),
       "s03": ("RNF-S-03", "T-P31", "RSW-31"), "i01": ("RNF-I-01", "T-P32", "RSW-32"),
       "o01": ("RNF-O-01", "T-P33", "RSW-33"), "p01": ("RNF-P-01", "T-P34", "RSW-34"),
       "m01": ("RNF-M-01", "T-P35", "RSW-36")}
ETIQ = {"fecha_ejecucion": "Fecha de ejecución", "version_sicob": "Versión del SICOB", "python": "Python",
        "sistema": "Sistema operativo", "base_de_datos": "Base de datos", "datos": "Datos", "librerias": "Librerías"}


def clasificar(nombre: str):
    m = re.match(r"test_rf(\d\d)_", nombre)
    if m:
        n = m.group(1)
        return f"RF-{n}", f"T-P{n}", f"RSW-{n}"
    m = re.match(r"test_rnf_(\w\d\d)_", nombre)
    if m:
        return RNF[m.group(1)]
    if nombre.startswith("test_adp01"):
        return "ADP-01", "T-P36", "RSW-37"
    if nombre.startswith("test_auth_"):
        return "RNF-S-01", "T-P29", "RSW-29"
    if nombre.startswith("test_anular"):
        return "RNF-S-02", "T-P30", "RSW-30"
    return "-", "-", "-"


def tipo(nombre: str) -> str:
    return "Negativa" if "negativo" in nombre else "Nominal" if "nominal" in nombre else "Complementaria"


def main():
    tree = ET.parse(RES / "junit.xml")
    suite = tree.getroot().find("testsuite") if tree.getroot().tag == "testsuites" else tree.getroot()
    filas = []
    for tc in suite.iter("testcase"):
        nombre = tc.get("name")
        estado = "Pasa"
        if tc.find("failure") is not None or tc.find("error") is not None:
            estado = "Falla"
        elif tc.find("skipped") is not None:
            estado = "Omitida"
        req, tp, rsw = clasificar(nombre)
        filas.append({"prueba": nombre, "archivo": tc.get("classname").split(".")[-1], "requisito": req, "ficha": tp,
                      "rsw": rsw, "tipo": tipo(nombre), "resultado": estado, "duracion_s": float(tc.get("time", 0))})
    fecha = datetime.fromisoformat(suite.get("timestamp")).strftime("%Y-%m-%d %H:%M") if suite.get("timestamp") \
        else datetime.now().strftime("%Y-%m-%d %H:%M")
    entorno = {"fecha_ejecucion": fecha, "version_sicob": config.VERSION, "python": platform.python_version(),
               "sistema": f"{platform.system()} {platform.release()}", "base_de_datos": "SQLite en memoria (una por prueba)",
               "datos": "sintéticos (seed + escenarios de prueba)"}
    try:
        import fastapi, pydantic, sqlalchemy, pytest  # noqa: E401
        entorno["librerias"] = f"FastAPI {fastapi.__version__}, SQLAlchemy {sqlalchemy.__version__}, " \
                               f"Pydantic {pydantic.__version__}, pytest {pytest.__version__}"
    except Exception:
        pass
    por_req = OrderedDict()
    for f in sorted(filas, key=lambda x: (x["requisito"][:3], x["requisito"])):
        r = por_req.setdefault(f["requisito"], {"ficha": f["ficha"], "rsw": f["rsw"], "total": 0, "pasa": 0,
                                               "nominal": 0, "negativa": 0, "complementaria": 0})
        r["total"] += 1
        r["pasa"] += f["resultado"] == "Pasa"
        r[f["tipo"].lower()] += 1
    total, ok = len(filas), sum(f["resultado"] == "Pasa" for f in filas)
    p01 = RES / "rnf_p01.json"
    medicion = json.loads(p01.read_text()) if p01.exists() else None
    resumen = {"entorno": entorno, "total": total, "pasan": ok, "fallan": total - ok,
               "duracion_total_s": round(float(suite.get("time", 0)), 2), "por_requisito": por_req,
               "rnf_p01": medicion}
    (RES / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2))
    with open(RES / "matriz_pruebas.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(filas)

    md = [f"# Resultados de pruebas del SICOB v{config.VERSION}", "",
          "Evidencia generada automáticamente a partir de `backend/test-results/junit.xml` (ejecución real).", "",
          "## Entorno", ""] + [f"- **{ETIQ.get(k, k)}:** {v}" for k, v in entorno.items()] + [
          "", "## Resumen", "", f"- Pruebas ejecutadas: **{total}**", f"- Pasan: **{ok}**", f"- Fallan: **{total - ok}**",
          f"- Duración total: {resumen['duracion_total_s']} s"]
    if medicion:
        md.append(f"- RNF-P-01 (un usuario, entorno local, 50 guardados): p95 = {medicion['p95_s']} s; media = {medicion['media_s']} s. "
                  "La carga de 15 usuarios concurrentes de la meta candidata no se ejecutó.")
    md += ["", "## Por requisito", "", "| Requisito | Ficha | RSW | Pruebas | Nominales | Negativas | Complementarias | Resultado |",
           "|---|---|---|---:|---:|---:|---:|---|"]
    for k, r in por_req.items():
        md.append(f"| {k} | {r['ficha']} | {r['rsw']} | {r['total']} | {r['nominal']} | {r['negativa']} | "
                  f"{r['complementaria']} | {'Pasa' if r['pasa'] == r['total'] else 'Falla'} ({r['pasa']}/{r['total']}) |")
    md += ["", "## Detalle", "", "| Prueba | Requisito | Tipo | Resultado | Duración (s) |", "|---|---|---|---|---:|"]
    for f in filas:
        md.append(f"| `{f['prueba']}` | {f['requisito']} | {f['tipo']} | {f['resultado']} | {f['duracion_s']:.3f} |")
    md += ["", "## No verificado por pruebas automáticas", "",
           "- RF-18 (detención R6): Won't en la ERS; no implementado.",
           "- RNF-U-01 (usabilidad sin asistencia): requiere prueba con usuarios de planta; pendiente.",
           "- RNF-D-01 (disponibilidad en turno noche y contingencia en papel): requiere despliegue en planta; pendiente.",
           "- RF-13: el archivo se genera y cuadra con el consolidado, pero su importación real en Contasis no se probó "
           "(formato pendiente Q-08, Q-25)."]
    (ROOT / "docs" / "resultados_pruebas.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{ok}/{total} pruebas pasan. Evidencia en {RES} y docs/resultados_pruebas.md")


if __name__ == "__main__":
    main()
