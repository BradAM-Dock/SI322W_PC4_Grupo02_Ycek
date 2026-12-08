# tasks.md — Tareas de implementación (estado real al 7-dic-2026)

| Tarea | Descripción | RSW | Entregable | Estado |
|---|---|---|---|---|
| TK-01 | Estructura del proyecto, configuración, base y reloj inyectable | — | `app/config.py`, `db.py`, `clock.py` | Hecha |
| TK-02 | Modelo de datos (23 entidades) | todas | `app/models.py` | Hecha |
| TK-03 | Autenticación, roles y auditoría de denegaciones | RSW-29, RSW-30 | `app/security.py`, `routers/auth.py` | Hecha |
| TK-04 | Hoja de producción: cabecera, consumo, producción, correcciones | RSW-01, RSW-02 | `routers/hojas.py` | Hecha |
| TK-05 | Cierre con R2 y cuadre R8, tolerancia configurable | RSW-03, RSW-24 | `services.evaluar_cierre` | Hecha |
| TK-06 | Firma V°B° y clasificación R7; anulación | RSW-04, RSW-05 | `routers/hojas.py` | Hecha |
| TK-07 | Avisos de partes pendientes y de lotes con diferencia | RSW-06, RSW-27 | `routers/avisos.py` | Hecha |
| TK-08 | Recepción APT, confirmación y Kardex | RSW-07, RSW-08 | `routers/inventario.py` | Hecha |
| TK-09 | MP por lote, pedidos de MP, guías, conciliación, lotes importados, suplentes | RSW-09, 10, 15, 27, 28 | `routers/materia_prima.py`, `admin.py` | Hecha |
| TK-10 | Conteo físico | RSW-11 | `routers/inventario.py` | Hecha |
| TK-11 | Consolidado, archivo para Contasis, indicadores | RSW-12, 13, 14 | `routers/costos.py` | Hecha |
| TK-12 | Calibración, no conforme, reingreso | RSW-16, 17, 26 | `routers/calidad.py` | Hecha |
| TK-13 | Pedidos, disponibilidad, órdenes, despacho, entrega | RSW-19 a 23 | `routers/ventas.py` | Hecha |
| TK-14 | Almacén de peletizado | RSW-25 | `routers/peletizado.py` | Hecha |
| TK-15 | Interfaz web por rol con balance de kilos | RSW-35 | `frontend/` | Hecha |
| TK-16 | Datos sintéticos y escenario de demostración | — | `app/seed.py` | Hecha |
| TK-17 | Suite de pruebas nominales y negativas | todas | `backend/tests/` (97 pruebas) | Hecha |
| TK-18 | Evidencia de ejecución y trazabilidad | — | `test-results/`, `docs/resultados_pruebas.md` | Hecha |
| TK-19 | Prueba de usabilidad con operarios (RNF-U-01) | RSW-35 | Acta de prueba | Pendiente (requiere planta) |
| TK-20 | Validación del formato con Contasis (Q-08, Q-25) | RSW-13 | Archivo aceptado por Contasis | Pendiente (requiere Costos) |
| TK-21 | Despliegue piloto en planta y medición de disponibilidad (RNF-D-01) | — | Informe de piloto | Pendiente |
| TK-22 | RF-18 detención R6 | — | — | Fuera de alcance (Won't) |
