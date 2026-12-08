# Repositorio PC4 — Grupo 02 — SICOB (Consorcio Ycek S.A.C.)

Ingeniería de Requisitos SI322W · UNI-FIIS · 2026-II · Docente: Ing. Tobías Aliaga Vilchez · Versión de entrega: 07/12/2026

## Participantes
- Araujo Bailón, Mauricio Manuel
- Aramburu Muñoz, Brad Justine
- Gamarra Ocrospoma, José Alejandro
- Sedano Sulcaray, Leonardo Gabriel
- Ramos Coveñas, Alvaro Frank
- Vidaurre Ramirez, Regis Johao
- Yacolca Alegría, José Miguel

## Estructura

| Carpeta | Contenido principal |
|---|---|
| 00_Control | Este README; `Inventario_Repositorio_Grupo02_v1.0.xlsx` (rutas, tamaños y huellas SHA-256; configuración CI; observaciones OBS de la PC3) |
| 01_Informe | `Informe_PC4_Grupo02_v1.0.docx/.pdf`; `antecedentes/` PC1 v3.1, PC2 v3.0, Informe PC3 v1.1 |
| 02_ERS | `ERS_Final_Grupo02_v1.0.docx/.pdf`; `Correspondencia_ISO29148_ERS_v1.0.xlsx`; `antecedentes/` ERS candidata v0.2 |
| 03_Evidencia_Real | `Indice_Evidencias_v1.0.md` (anonimizado; originales confidenciales no incluidos) |
| 04_Modelos_Editables | BPMN (.bpmn), UML (.puml), contexto, B/D/A/T, estados y DFD (.dot) con `exportaciones/` |
| 05_Catalogos_Matrices | `Catalogo_Maestro_Grupo02_v1.0.xlsx` (necesidades, requisitos, reglas, datos, diccionario, flujos, interfaces, HU, HUAC, backlog, CU, trazas, decisiones, preguntas, cobertura) |
| 06_Verificacion_Validacion | `Registro_VyV_Grupo02_v1.0.xlsx` (checklist v0.2 y v1.0, hallazgos, validación, ejecución de pruebas, fichas) |
| 07_Configuracion_Cambios | `Configuracion_Cambios_Grupo02_v1.0.xlsx` (inventario CI, línea base candidata, CR-01 a CR-03, ficha CR-03, asignación RSW) |
| 08_Seleccion | `Seleccion_Solucion_Grupo02_v1.0.xlsx` (eliminatorios, fit-gap, criterios, costos, beneficios, economía, sensibilidad, riesgos, recomendación; con fórmulas) |
| 09_SDD_MVP | `sicob/` (software 1.0.0, docs SDD, pruebas y resultados) y `evidencia_ui/` |

## Versiones vigentes

| Artefacto | Versión | Estado |
|---|---|---|
| PC1 | v3.1 | Entregado (PC1) |
| PC2 | v3.0 | Entregado (PC2) |
| Informe PC3 | v1.1 | Configuración de referencia PC3 |
| ERS candidata | v0.2 | Configuración de referencia PC3 |
| ERS final | v1.0 | Final académica; no aprobada por la empresa |
| Informe final PC4 | v1.0 | Final académica |
| BPMN AS-IS de negocio | v3 | Revisado por EE-04 |
| BPMN AS-IS de abastecimiento | v1 | Elaborado |
| BPMN TO-BE | v2.0 | Propuesto |
| BPMN TO-BE de abastecimiento | v1.0 | Propuesto |
| UML de casos de uso | v1.1 | Propuesto |
| DFD de contexto y nivel 1 | v1.0 | Nuevo |
| Contexto, B/D/A/T y estados | v1.0 | Nuevo |
| Catálogo maestro y matrices | v1.0 | Generado desde la ERS |
| Registro de V&V | v1.0 | Ejecutado (autoinspección) |
| Configuración y cambios | v1.0 | Vigente |
| Selección de solución | v1.0 | Recomendación condicionada |
| SICOB MVP (código, pruebas, SDD) | 1.0.0 | Ejecutable; 97/97 pruebas pasan |

## Reproducir el MVP

```bash
cd 09_SDD_MVP/sicob
./iniciar.sh      # o iniciar.bat en Windows → http://localhost:8000
./probar.sh       # 97 pruebas y evidencia en backend/test-results/
```

## Límites declarados

- Ningún documento está aprobado por la empresa; la validación de requisitos está pendiente (VAL-03 a VAL-09).
- Los datos del MVP son sintéticos; los costos de la selección son supuestos del equipo, no cotizaciones.
- No hay observaciones escritas del docente sobre la PC3: se aplicó autoinspección (OBS-01 a OBS-17).
