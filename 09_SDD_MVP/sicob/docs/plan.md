# plan.md — Plan técnico del SICOB v1.0.0

## Arquitectura

```
Navegador (SPA HTML/CSS/JS, por rol)
        │  HTTPS/JSON, token Bearer
        ▼
FastAPI (app/main.py)
  ├─ security.py   autenticación PBKDF2 + sesiones, require_roles(), deny() con auditoría
  ├─ services.py   reglas: R2 (faltantes), R7 (plazo), R8 (cuadre), Kardex, parámetros
  ├─ routers/      hojas · inventario · materia_prima · peletizado · calidad · ventas · costos · avisos · admin
  └─ models.py     SQLAlchemy 2.0 (23 tablas)
        │
        ▼
SQLite (sicob.db)  — reemplazable por PostgreSQL/SQL Server cambiando SICOB_DB
        │
        └─ Archivo CSV de intercambio → Costos → Contasis (IF-01, formato provisional)
```

| Decisión | Elección | Razón |
|---|---|---|
| Lenguaje | Python 3.11+ | Conocido por el equipo; FastAPI valida tipos y genera la documentación de la API (`/docs`). |
| Persistencia | SQLite con SQLAlchemy | Cero instalación para el MVP; el ORM permite migrar a SQL Server sin reescribir reglas. |
| Interfaz | SPA sin dependencias, servida por el backend | Funciona sin internet en planta y sin paso de compilación. |
| Seguridad | Contraseñas PBKDF2-SHA256 (200 000 iteraciones), token aleatorio con vencimiento | Cumple RNF-S-01 sin servicios externos. |
| Reloj | Módulo `clock` inyectable | Permite probar R7 (firma a H+50 y H+70) y avisos sin esperar. |
| Pruebas | pytest + TestClient, base en memoria nueva por prueba | Aisladas y repetibles; evidencia en JUnit XML. |

## Modelo de datos (resumen)

Usuario, Sesión, Parámetro, Artículo, Máquina, Pedido, OrdenTrabajo, HojaProduccion, Consumo, Producción, MovimientoKardex, RecepcionAPT, PedidoMP, MovimientoMP, LoteMP, ConteoFisico, Calibración, NoConforme, Reingreso, Despacho, Consolidado, Aviso, Auditoría. Corresponden a las entidades DAT-__/D-__ de la ERS.

## Reglas implementadas

- **R2 (RF-03):** turno, responsable, etapa, máquina y orden obligatorios para cerrar; además debe existir al menos un registro de producción.
- **R8 (RF-24):** |ingreso − (PT + merma + desperdicio + evaporación + saldo)| ≤ ingreso × tolerancia %. Ingreso = consumos + saldo inicial en máquina.
- **R7 (RF-05):** A_TIEMPO si la firma es ≤ cierre del turno + plazo; el turno noche cierra al día siguiente.
- **R1 (RF-09):** todo movimiento de MP exige motivo; la salida no supera el saldo del lote.
- **R10 (RF-26):** la prueba de calibración y lo no conforme reingresan como scrap interno (SCR-INT) vinculado a orden y lote.

## Riesgos técnicos y mitigación

| Riesgo | Mitigación |
|---|---|
| Formato real de Contasis distinto al provisional | Generador aislado en `costos.lineas_contasis`; cambiarlo no afecta reglas. |
| Conectividad en planta (G-T-01) | Servidor local en la red de la planta; contingencia en papel (RNF-D-01) con registro posterior que guarda fecha de recepción. |
| Concurrencia de SQLite con muchos usuarios | Migrar a PostgreSQL o SQL Server con la variable `SICOB_DB`. |
