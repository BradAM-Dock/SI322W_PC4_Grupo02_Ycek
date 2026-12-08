# Resultados de pruebas del SICOB v1.0.0

Evidencia generada automáticamente a partir de `backend/test-results/junit.xml` (ejecución real).

## Entorno

- **Fecha de ejecución:** 2026-12-07 14:03
- **Versión del SICOB:** 1.0.0
- **Python:** 3.13.18
- **Sistema operativo:** Linux 6.18.44-fc-v1300
- **Base de datos:** SQLite en memoria (una por prueba)
- **Datos:** sintéticos (seed + escenarios de prueba)
- **Librerías:** FastAPI 0.115.6, SQLAlchemy 2.0.36, Pydantic 2.10.4, pytest 8.3.4

## Resumen

- Pruebas ejecutadas: **97**
- Pasan: **97**
- Fallan: **0**
- Duración total: 25.86 s
- RNF-P-01 (un usuario, entorno local, 50 guardados): p95 = 0.0111 s; media = 0.0079 s. La carga de 15 usuarios concurrentes de la meta candidata no se ejecutó.

## Por requisito

| Requisito | Ficha | RSW | Pruebas | Nominales | Negativas | Complementarias | Resultado |
|---|---|---|---:|---:|---:|---:|---|
| ADP-01 | T-P36 | RSW-37 | 1 | 0 | 0 | 1 | Pasa (1/1) |
| RF-01 | T-P01 | RSW-01 | 4 | 1 | 3 | 0 | Pasa (4/4) |
| RF-02 | T-P02 | RSW-02 | 5 | 1 | 4 | 0 | Pasa (5/5) |
| RF-03 | T-P03 | RSW-03 | 3 | 1 | 2 | 0 | Pasa (3/3) |
| RF-04 | T-P04 | RSW-04 | 5 | 1 | 3 | 1 | Pasa (5/5) |
| RF-05 | T-P05 | RSW-05 | 4 | 1 | 1 | 2 | Pasa (4/4) |
| RF-06 | T-P06 | RSW-06 | 3 | 1 | 1 | 1 | Pasa (3/3) |
| RF-07 | T-P07 | RSW-07 | 3 | 1 | 1 | 1 | Pasa (3/3) |
| RF-08 | T-P08 | RSW-08 | 3 | 1 | 2 | 0 | Pasa (3/3) |
| RF-09 | T-P09 | RSW-09 | 3 | 1 | 2 | 0 | Pasa (3/3) |
| RF-10 | T-P10 | RSW-10 | 3 | 1 | 1 | 1 | Pasa (3/3) |
| RF-11 | T-P11 | RSW-11 | 2 | 1 | 1 | 0 | Pasa (2/2) |
| RF-12 | T-P12 | RSW-12 | 3 | 1 | 1 | 1 | Pasa (3/3) |
| RF-13 | T-P13 | RSW-13 | 2 | 1 | 1 | 0 | Pasa (2/2) |
| RF-14 | T-P14 | RSW-14 | 2 | 1 | 1 | 0 | Pasa (2/2) |
| RF-15 | T-P15 | RSW-15 | 2 | 1 | 0 | 1 | Pasa (2/2) |
| RF-16 | T-P16 | RSW-16 | 2 | 1 | 1 | 0 | Pasa (2/2) |
| RF-17 | T-P17 | RSW-17 | 2 | 1 | 1 | 0 | Pasa (2/2) |
| RF-19 | T-P19 | RSW-19 | 3 | 1 | 1 | 1 | Pasa (3/3) |
| RF-20 | T-P20 | RSW-20 | 2 | 1 | 0 | 1 | Pasa (2/2) |
| RF-21 | T-P21 | RSW-21 | 4 | 1 | 2 | 1 | Pasa (4/4) |
| RF-22 | T-P22 | RSW-22 | 2 | 1 | 1 | 0 | Pasa (2/2) |
| RF-23 | T-P23 | RSW-23 | 2 | 1 | 1 | 0 | Pasa (2/2) |
| RF-24 | T-P24 | RSW-24 | 5 | 1 | 2 | 2 | Pasa (5/5) |
| RF-25 | T-P25 | RSW-25 | 3 | 1 | 2 | 0 | Pasa (3/3) |
| RF-26 | T-P26 | RSW-26 | 3 | 1 | 1 | 1 | Pasa (3/3) |
| RF-27 | T-P27 | RSW-27 | 4 | 1 | 1 | 2 | Pasa (4/4) |
| RF-28 | T-P28 | RSW-28 | 4 | 1 | 3 | 0 | Pasa (4/4) |
| RNF-I-01 | T-P32 | RSW-32 | 2 | 0 | 0 | 2 | Pasa (2/2) |
| RNF-M-01 | T-P35 | RSW-36 | 1 | 0 | 0 | 1 | Pasa (1/1) |
| RNF-O-01 | T-P33 | RSW-33 | 1 | 0 | 0 | 1 | Pasa (1/1) |
| RNF-P-01 | T-P34 | RSW-34 | 1 | 0 | 0 | 1 | Pasa (1/1) |
| RNF-S-01 | T-P29 | RSW-29 | 4 | 0 | 0 | 4 | Pasa (4/4) |
| RNF-S-02 | T-P30 | RSW-30 | 3 | 0 | 0 | 3 | Pasa (3/3) |
| RNF-S-03 | T-P31 | RSW-31 | 1 | 0 | 0 | 1 | Pasa (1/1) |

## Detalle

| Prueba | Requisito | Tipo | Resultado | Duración (s) |
|---|---|---|---|---:|
| `test_rf07_nominal_recepcion_sin_firma_queda_pendiente_de_parte` | RF-07 | Nominal | Pasa | 0.409 |
| `test_rf07_negativo_rol_no_autorizado` | RF-07 | Negativa | Pasa | 0.246 |
| `test_rf07_firma_posterior_habilita_confirmacion` | RF-07 | Complementaria | Pasa | 0.324 |
| `test_rf08_nominal_confirma_kilos_verificados_y_actualiza_kardex` | RF-08 | Nominal | Pasa | 0.367 |
| `test_rf08_negativo_sin_firma_no_permite_confirmar` | RF-08 | Negativa | Pasa | 0.337 |
| `test_rf08_negativo_no_confirma_dos_veces` | RF-08 | Negativa | Pasa | 0.339 |
| `test_rf11_nominal_conteo_96_frente_a_saldo_100` | RF-11 | Nominal | Pasa | 0.313 |
| `test_rf11_negativo_conteo_por_rol_no_autorizado` | RF-11 | Negativa | Pasa | 0.089 |
| `test_rf25_nominal_ingreso_salida_y_saldo_por_tipo` | RF-25 | Nominal | Pasa | 0.184 |
| `test_rf25_negativo_salida_mayor_al_saldo` | RF-25 | Negativa | Pasa | 0.123 |
| `test_rf25_negativo_tipo_no_peletizado` | RF-25 | Negativa | Pasa | 0.114 |
| `test_rf16_nominal_calibracion_vinculada_a_orden_y_maquina` | RF-16 | Nominal | Pasa | 0.204 |
| `test_rf16_negativo_otro_rol_no_da_conformidad` | RF-16 | Negativa | Pasa | 0.172 |
| `test_rf17_nominal_no_conforme_excluido_del_disponible` | RF-17 | Nominal | Pasa | 0.411 |
| `test_rf17_negativo_sin_motivo` | RF-17 | Negativa | Pasa | 0.116 |
| `test_rf26_nominal_reingreso_600kg_como_scrap_interno` | RF-26 | Nominal | Pasa | 0.307 |
| `test_rf26_negativo_sin_orden_o_sin_lote` | RF-26 | Negativa | Pasa | 0.229 |
| `test_rf26_no_reingresa_dos_veces_el_mismo_no_conforme` | RF-26 | Complementaria | Pasa | 0.246 |
| `test_rf19_nominal_pedido_con_identificador_unico` | RF-19 | Nominal | Pasa | 0.124 |
| `test_rf19_negativo_falta_dato_obligatorio` | RF-19 | Negativa | Pasa | 0.115 |
| `test_rf19_vendedor_ve_solo_su_cartera` | RF-19 | Complementaria | Pasa | 0.269 |
| `test_rf20_nominal_500_disponibles_y_100_pendientes_de_parte` | RF-20 | Nominal | Pasa | 0.423 |
| `test_rf20_sin_saldo` | RF-20 | Complementaria | Pasa | 0.114 |
| `test_rf21_nominal_orden_vinculada_al_pedido` | RF-21 | Nominal | Pasa | 0.174 |
| `test_rf21_orden_para_stock_vinculada_a_decision_de_gerencia` | RF-21 | Complementaria | Pasa | 0.117 |
| `test_rf21_negativo_sin_pedido_ni_stock_se_rechaza` | RF-21 | Negativa | Pasa | 0.096 |
| `test_rf21_negativo_stock_solo_por_gerencia` | RF-21 | Negativa | Pasa | 0.091 |
| `test_rf22_nominal_despacho_descuenta_kardex` | RF-22 | Nominal | Pasa | 0.356 |
| `test_rf22_negativo_sin_saldo_no_permite` | RF-22 | Negativa | Pasa | 0.337 |
| `test_rf23_nominal_entrega_cierra_y_compara_fechas` | RF-23 | Nominal | Pasa | 0.395 |
| `test_rf23_negativo_pedido_no_despachado` | RF-23 | Negativa | Pasa | 0.121 |
| `test_rf12_nominal_solo_firmadas_y_cuadradas_y_pendientes_aparte` | RF-12 | Nominal | Pasa | 0.596 |
| `test_rf12_negativo_rol_no_autorizado` | RF-12 | Negativa | Pasa | 0.102 |
| `test_rf12_confirmar_marca_consolidado_y_no_repite` | RF-12 | Complementaria | Pasa | 0.712 |
| `test_rf13_nominal_archivo_contasis_con_mismos_totales_y_codigo` | RF-13 | Nominal | Pasa | 0.845 |
| `test_rf13_negativo_otro_rol_no_genera_archivo` | RF-13 | Negativa | Pasa | 0.741 |
| `test_rf14_nominal_20_hojas_14_a_tiempo_16_cuadradas` | RF-14 | Nominal | Pasa | 1.228 |
| `test_rf14_negativo_vendedor_no_consulta_indicadores` | RF-14 | Negativa | Pasa | 0.097 |
| `test_rf01_nominal_registra_consumo_con_usuario_y_hora` | RF-01 | Nominal | Pasa | 0.252 |
| `test_rf01_negativo_codigo_no_registrado` | RF-01 | Negativa | Pasa | 0.221 |
| `test_rf01_negativo_kilos_negativos_o_cero` | RF-01 | Negativa | Pasa | 0.241 |
| `test_rf01_negativo_sin_unidad_kg` | RF-01 | Negativa | Pasa | 0.256 |
| `test_rf02_nominal_guarda_pt_merma_desperdicio_evaporacion_saldo` | RF-02 | Nominal | Pasa | 0.207 |
| `test_rf02_negativo_cantidad_no_numerica_indica_campo` | RF-02 | Negativa | Pasa | 0.211 |
| `test_rf02_negativo_sin_cantidad` | RF-02 | Negativa | Pasa | 0.253 |
| `test_rf02_negativo_merma_sin_motivo` | RF-02 | Negativa | Pasa | 0.231 |
| `test_rf02_negativo_producto_de_otra_etapa` | RF-02 | Negativa | Pasa | 0.240 |
| `test_rf03_negativo_sin_maquina_queda_incompleto` | RF-03 | Negativa | Pasa | 0.275 |
| `test_rf03_negativo_lista_todos_los_faltantes` | RF-03 | Negativa | Pasa | 0.125 |
| `test_rf03_nominal_con_todos_los_campos_pasa_a_cuadre` | RF-03 | Nominal | Pasa | 0.280 |
| `test_rf24_nominal_1000_ingresados_1000_salidas_cuadra` | RF-24 | Nominal | Pasa | 0.267 |
| `test_rf24_negativo_960_salidas_tolerancia_1pct_no_cuadra` | RF-24 | Negativa | Pasa | 0.250 |
| `test_rf24_tolerancia_configurada_por_costos` | RF-24 | Complementaria | Pasa | 0.289 |
| `test_rf24_negativo_tolerancia_no_la_cambia_otro_rol` | RF-24 | Negativa | Pasa | 0.168 |
| `test_rf24_correccion_en_origen_tras_no_cuadra` | RF-24 | Complementaria | Pasa | 0.311 |
| `test_rf04_nominal_firma_registra_identidad_fecha_hora` | RF-04 | Nominal | Pasa | 0.263 |
| `test_rf04_negativo_rol_sin_permiso_no_firma_y_queda_registrado` | RF-04 | Negativa | Pasa | 0.312 |
| `test_rf04_negativo_solo_firma_el_responsable_asignado` | RF-04 | Negativa | Pasa | 0.291 |
| `test_rf04_negativo_no_firma_hoja_que_no_cuadra` | RF-04 | Negativa | Pasa | 0.260 |
| `test_rf04_hoja_firmada_ya_no_se_modifica` | RF-04 | Complementaria | Pasa | 0.273 |
| `test_rf05_nominal_h_mas_50_a_tiempo` | RF-05 | Nominal | Pasa | 0.247 |
| `test_rf05_negativo_h_mas_70_fuera_de_plazo` | RF-05 | Negativa | Pasa | 0.240 |
| `test_rf05_limite_exacto_h_mas_60_a_tiempo` | RF-05 | Complementaria | Pasa | 0.238 |
| `test_rf05_turno_noche_cruza_medianoche` | RF-05 | Complementaria | Pasa | 0.265 |
| `test_rf06_nominal_aviso_a_jefatura_con_turno_responsable_y_diferencia` | RF-06 | Nominal | Pasa | 0.283 |
| `test_rf06_no_bloquea_ni_devuelve_la_hoja` | RF-06 | Complementaria | Pasa | 0.247 |
| `test_rf06_negativo_sin_aviso_antes_del_plazo_y_sin_duplicados` | RF-06 | Negativa | Pasa | 0.291 |
| `test_anular_hoja_con_motivo` | RNF-S-02 | Complementaria | Pasa | 0.214 |
| `test_rf09_nominal_ingreso_asociado_a_guia_y_lote` | RF-09 | Nominal | Pasa | 0.153 |
| `test_rf09_negativo_sin_motivo_r1_no_guarda` | RF-09 | Negativa | Pasa | 0.095 |
| `test_rf09_salida_por_lote_y_negativo_saldo_insuficiente` | RF-09 | Negativa | Pasa | 0.126 |
| `test_rf10_nominal_conciliacion_por_lote` | RF-10 | Nominal | Pasa | 0.347 |
| `test_rf10_negativo_dato_faltante_marca_no_conciliable` | RF-10 | Negativa | Pasa | 0.140 |
| `test_rf10_lote_cerrado_muestra_perdida_por_humedad` | RF-10 | Complementaria | Pasa | 0.181 |
| `test_rf15_nominal_pedido_50t_guias_30t_incompletas` | RF-15 | Nominal | Pasa | 0.223 |
| `test_rf15_guias_completas` | RF-15 | Complementaria | Pasa | 0.246 |
| `test_rf27_nominal_neto_11700_y_diferencia_para_compras` | RF-27 | Nominal | Pasa | 0.171 |
| `test_rf27_decision_de_compras_es_humana` | RF-27 | Complementaria | Pasa | 0.187 |
| `test_rf27_negativo_impurezas_mayores_al_bruto` | RF-27 | Negativa | Pasa | 0.177 |
| `test_rf27_sin_diferencia_no_marca` | RF-27 | Complementaria | Pasa | 0.182 |
| `test_rf28_nominal_suplente_autorizado_registra_con_ambas_fechas` | RF-28 | Nominal | Pasa | 0.151 |
| `test_rf28_negativo_no_autorizado_rechazado_y_registrado` | RF-28 | Negativa | Pasa | 0.173 |
| `test_rf28_negativo_designacion_vencida` | RF-28 | Negativa | Pasa | 0.175 |
| `test_rf28_negativo_solo_la_gerencia_designa` | RF-28 | Negativa | Pasa | 0.165 |
| `test_auth_credenciales_invalidas_rechazadas_y_registradas` | RNF-S-01 | Complementaria | Pasa | 0.174 |
| `test_auth_sin_token_401` | RNF-S-01 | Complementaria | Pasa | 0.070 |
| `test_auth_password_no_se_guarda_en_claro` | RNF-S-01 | Complementaria | Pasa | 0.062 |
| `test_rnf_s01_matriz_de_acciones_sensibles_por_rol` | RNF-S-01 | Complementaria | Pasa | 0.523 |
| `test_rnf_s02_modificacion_guarda_usuario_fecha_y_valor_anterior` | RNF-S-02 | Complementaria | Pasa | 0.308 |
| `test_rnf_s02_firma_y_anulacion_quedan_auditadas` | RNF-S-02 | Complementaria | Pasa | 0.360 |
| `test_rnf_s03_reportes_solo_muestran_alias_de_rol` | RNF-S-03 | Complementaria | Pasa | 0.327 |
| `test_rnf_i01_conserva_identificadores_en_registros_relacionados` | RNF-I-01 | Complementaria | Pasa | 0.292 |
| `test_rnf_i01_rechaza_texto_en_cantidades_y_fechas_invalidas` | RNF-I-01 | Complementaria | Pasa | 0.086 |
| `test_rnf_o01_el_sistema_no_firma_ni_decide_por_las_personas` | RNF-O-01 | Complementaria | Pasa | 0.258 |
| `test_rnf_p01_tiempo_de_guardado_de_registro` | RNF-P-01 | Complementaria | Pasa | 0.596 |
| `test_rnf_m01_plazo_r7_configurable_por_gerencia_y_auditado` | RNF-M-01 | Complementaria | Pasa | 0.389 |
| `test_adp01_nueva_maquina_y_articulo_por_configuracion` | ADP-01 | Complementaria | Pasa | 0.263 |

## No verificado por pruebas automáticas

- RF-18 (detención R6): Won't en la ERS; no implementado.
- RNF-U-01 (usabilidad sin asistencia): requiere prueba con usuarios de planta; pendiente.
- RNF-D-01 (disponibilidad en turno noche y contingencia en papel): requiere despliegue en planta; pendiente.
- RF-13: el archivo se genera y cuadra con el consolidado, pero su importación real en Contasis no se probó (formato pendiente Q-08, Q-25).
