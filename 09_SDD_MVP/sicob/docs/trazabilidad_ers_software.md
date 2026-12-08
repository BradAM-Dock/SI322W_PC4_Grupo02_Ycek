# Trazabilidad ERS ↔ software (SICOB 1.0.0)

Necesidad → HU → requisito → RSW → módulo → ficha de prueba → resultado real (backend/test-results/resumen.json).

| Origen (necesidad · brecha · tarea TO-BE) | HU | Requisito | RSW | Módulo | Ficha | Pruebas (pasan/total) |
|---|---|---|---|---|---|---|
| N-03 · G-D-01 · TB-09, TB-14 | HU-01 | RF-01 | RSW-01 | `routers/hojas.py` | T-P01 | 4/4 |
| N-03, N-12 · G-D-01 · TB-09, TB-14 | HU-01 | RF-02 | RSW-02 | `routers/hojas.py` | T-P02 | 5/5 |
| N-01, N-02, N-03 · G-D-03 · TB-16 | HU-01 | RF-03 | RSW-03 | `routers/hojas.py` | T-P03 | 3/3 |
| N-01, N-06 · G-N-01, G-D-03 · TB-15, TB-19 | HU-02 | RF-04 | RSW-04 | `routers/hojas.py` | T-P04 | 5/5 |
| N-01 · G-D-03 · TB-16, TB-19 · KPI-01 | HU-02 | RF-05 | RSW-05 | `routers/hojas.py` | T-P05 | 4/4 |
| N-01, N-06 · G-N-01 · TB-17 | HU-03 | RF-06 | RSW-06 | `routers/avisos.py` | T-P06 | 3/3 |
| N-02 · G-D-02 · TB-20 · F-02, F-04 | HU-04 | RF-07 | RSW-07 | `routers/inventario.py` | T-P07 | 3/3 |
| N-02 · G-D-02, G-A-01 · TB-21, TB-22 · R12, R16 | HU-04 | RF-08 | RSW-08 | `routers/inventario.py` | T-P08 | 3/3 |
| N-07, N-04 · G-N-03, G-D-01 · TB-06, TB-08, TA-08 | HU-05 | RF-09 | RSW-09 | `routers/materia_prima.py` | T-P09 | 3/3 |
| N-07, N-16 · G-N-03, G-D-05 · TB-08 | HU-06 | RF-10 | RSW-10 | `routers/materia_prima.py` | T-P10 | 3/3 |
| N-08 · G-N-03 · KPI-02 | HU-07 | RF-11 | RSW-11 | `routers/inventario.py` | T-P11 | 2/2 |
| N-01 · G-A-02 · TB-23 · R14, R15 | HU-08 | RF-12 | RSW-12 | `routers/costos.py` | T-P12 | 3/3 |
| N-01 · G-A-02 · TB-23 · IF-01 | HU-08 | RF-13 | RSW-13 | `routers/costos.py` | T-P13 | 2/2 |
| N-01, N-06, N-13 · G-D-03, G-D-04 · KPI-01, KPI-10 | HU-14 | RF-14 | RSW-14 | `routers/costos.py` | T-P14 | 2/2 |
| N-04 · TA-12 · R5, R17 | HU-13 | RF-15 | RSW-15 | `routers/materia_prima.py` | T-P15 | 2/2 |
| N-05 · G-N-04, G-D-01 · TB-12 · R11 | HU-09 | RF-16 | RSW-16 | `routers/calidad.py` | T-P16 | 2/2 |
| N-05, N-15 · G-N-04 · TB-13 | HU-09 | RF-17 | RSW-17 | `routers/calidad.py` | T-P17 | 2/2 |
| N-05 · R6 | HU-09 | RF-18 | — | — | — | No implementado (Won't) |
| N-09 · G-N-02 · TB-01 | HU-10 | RF-19 | RSW-19 | `routers/ventas.py` | T-P19 | 3/3 |
| N-09, N-02 · G-D-02 · TB-02 · R9 | HU-10 | RF-20 | RSW-20 | `routers/ventas.py` | T-P20 | 2/2 |
| N-10 · G-N-02 · TB-03, TB-04 · R9 | HU-11 | RF-21 | RSW-21 | `routers/ventas.py` | T-P21 | 4/4 |
| N-11 · G-N-02 · TB-26 | HU-12 | RF-22 | RSW-22 | `routers/ventas.py` | T-P22 | 2/2 |
| N-11, N-12 · G-N-02 · TB-27 · KPI-08 | HU-12 | RF-23 | RSW-23 | `routers/ventas.py` | T-P23 | 2/2 |
| N-13 · G-D-04 · TB-09, TB-16 · R8 | HU-15 | RF-24 | RSW-24 | `routers/hojas.py` | T-P24 | 5/5 |
| N-14 · G-D-05 · TB-07, TB-10, TB-11 | HU-16 | RF-25 | RSW-25 | `routers/peletizado.py` | T-P25 | 3/3 |
| N-15 · G-N-04 · TB-13 · R10 | HU-17 | RF-26 | RSW-26 | `routers/calidad.py` | T-P26 | 3/3 |
| N-16 · G-D-05 · TA-08, TA-10 · R13 | HU-18 | RF-27 | RSW-27 | `routers/materia_prima.py` | T-P27 | 4/4 |
| N-17 · G-N-05 · TA-09 | HU-19 | RF-28 | RSW-28 | `routers/materia_prima.py` | T-P28 | 4/4 |
| — | — | RNF-S-01 | RSW-29 | `security.py` | T-P29 | 4/4 |
| — | — | RNF-S-02 | RSW-30 | `security.audit` | T-P30 | 3/3 |
| — | — | RNF-S-03 | RSW-31 | `models.Usuario.alias` | T-P31 | 1/1 |
| — | — | RNF-I-01 | RSW-32 | `common.py, services.articulo_valido` | T-P32 | 2/2 |
| — | — | RNF-O-01 | RSW-33 | `avisos.py` | T-P33 | 1/1 |
| — | — | RNF-P-01 | RSW-34 | `tests/test_rnf.py` | T-P34 | 1/1 |
| — | — | RNF-U-01 | RSW-35 | `frontend/` | — | Sin prueba automática (demostración) |
| — | — | RNF-M-01 | RSW-36 | `costos.py (parámetros)` | T-P35 | 1/1 |
| — | — | ADP-01 | RSW-37 | `admin.py` | T-P36 | 1/1 |
