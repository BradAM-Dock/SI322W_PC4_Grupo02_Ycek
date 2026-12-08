# SICOB — Sistema de Control de Operaciones y Bobinas (MVP)

Producto mínimo viable del Grupo 02 (Ingeniería de Requisitos, FIIS UNI 2026-II) para Consorcio Ycek. Implementa los requisitos de la ERS final: hoja de producción con cuadre de kilos y firma V°B° a tiempo, recepción e ingreso al almacén de producto terminado, materia prima por lote, peletizado, calidad y reciclaje interno, pedidos y despacho, consolidado para Costos con archivo para Contasis, indicadores, avisos y auditoría.

> **Datos sintéticos.** Ningún dato de este repositorio es de la empresa. Los usuarios se identifican por alias de rol. Los parámetros (tolerancia, plazo, turnos, cuentas) son ilustrativos y configurables.

## Requisitos

- Python 3.11 o superior.
- Navegador moderno (Chrome, Edge o Firefox).

## Iniciar

```bash
# Linux / macOS
./iniciar.sh
# Windows
iniciar.bat
```

El script instala las dependencias, crea `backend/sicob.db` con el escenario de demostración (semana del 30-nov al 6-dic-2026) y abre el servidor en **http://localhost:8000**. La documentación interactiva de la API está en http://localhost:8000/docs.

Manual, desde `backend/`:

```bash
pip install -r requirements.txt
python -m app.seed --demo          # solo la primera vez
python -m uvicorn app.main:app --port 8000
```

Para empezar de cero, borra `backend/sicob.db`. Para otro motor de base de datos, define `SICOB_DB` (URL de SQLAlchemy).

## Usuarios de demostración

Contraseña de todos: `Sicob2026!` (cámbiala al instalar).

| Usuario | Rol | Qué puede probar |
|---|---|---|
| operario1, operario2 | Operario / Asistente de Producción | Abrir hoja, registrar consumo y producción, cerrar y verificar. operario2 está designado como suplente de ingresos de MP. |
| jefatura1, jefatura2 | Responsable de turno / Jefatura de Planta | Firmar V°B° (solo sus hojas), anular, órdenes de pedido, avisos de partes pendientes. |
| jefeplanta | Jefe de Planta | Calibración y V°B°, producto no conforme, reingreso a reciclaje. |
| almacen1, almacen2 | Almacén (APT y MP) | Recepciones, confirmación con kilos verificados, ingresos y salidas de MP, lotes importados, despachos, conteos. |
| pelet1 | Almacén de peletizado | Ingresos y entregas de peletizado con saldo por tipo. |
| vendedor1, vendedor2 | Vendedor | Pedidos de su cartera, disponibilidad, registro de entrega. |
| costos1 | Analista de Costos | Consolidado, archivo para Contasis, indicadores, tolerancia de cuadre. |
| contador1 | Contador | Estado de guías por pedido de MP, consolidados. |
| compras1 | Compras e Importaciones | Pedidos de MP, decisión sobre lotes con diferencia. |
| gerente | Gerente | Indicadores, órdenes para stock, suplentes, plazo y turnos, auditoría. |
| admin | Administrador | Usuarios, catálogo de artículos y máquinas, auditoría. |

## Recorrido sugerido (5 minutos)

1. `operario1` → **Hojas de producción › Nueva hoja**, registra un consumo de 1 000 kg y una producción que sume 1 000 kg; **Cerrar y verificar** → queda *Por firmar*.
2. `jefatura1` → abre la hoja y **Firmar V°B°** → *Firmada · A tiempo* o *Fuera de plazo*.
3. `almacen1` → **Producto terminado › Registrar recepción** y **Confirmar ingreso** → el Kardex sube.
4. `vendedor1` → **Pedidos y despacho › Disponibilidad**: disponible y pendiente de parte por separado.
5. `costos1` → **Consolidado para Costos**: solo hojas firmadas y cuadradas; pendientes aparte; confirmar y descargar el CSV.
6. `admin` o `gerente` → **Auditoría**: cada acción y cada intento denegado.

## Pruebas

```bash
./probar.sh
```

Ejecuta 97 pruebas (nominales y negativas por requisito) y genera la evidencia en `backend/test-results/` (`junit.xml`, `pytest_salida.txt`, `matriz_pruebas.csv`, `resumen.json`) y el informe `docs/resultados_pruebas.md`.

## Estructura

```
sicob/
├─ backend/
│  ├─ app/            main, config, db, clock, models, security, services, seed, routers/
│  ├─ tests/          pruebas por requisito (RF/RNF)
│  └─ test-results/   evidencia de la última ejecución
├─ frontend/          index.html, styles.css, app.js
├─ docs/              constitucion, spec, plan, tasks, trazabilidad, resultados de pruebas
└─ tools/             reporte_pruebas.py
```

## Alcance y límites

Ver `docs/spec.md` (sección *Requisitos no implementados o parcialmente verificados*). En resumen: RF-18 no se implementa (Won't); el formato del archivo para Contasis es provisional; RNF-U-01 y RNF-D-01 requieren prueba en planta; el MVP no es un despliegue productivo ni cuenta con aprobación de la empresa.
