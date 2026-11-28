# E28 — Informe de resultados de validación del pipeline PSG

**Proyecto:** Observatorio de Salud Respiratoria — Instituto Neumológico del Oriente (INO)\
**Paquete de trabajo:** PT07 — Validación y despliegue\
**Fecha de ejecución:** 28 de noviembre de 2026\
**Versión de código evaluada:** commit `1853c66`\
**Estado:** completada y cerrada formalmente el 28/11/2026, con limpieza autorizada y verificada.\
**Documento de referencia:** `docs/pt07_validacion_despliegue.md`.

## 1. Resumen ejecutivo

Se realizó una validación operativa del pipeline PSG con documentos reales, en un entorno aislado de producción. Se comprobó la extracción, auditoría, transformación, carga incremental, archivado, deduplicación, reanudación y recuperación ante pérdida de confirmación de una carga remota.

Se procesaron 340 documentos únicos en dos lotes (285 y 55). La tabla principal de validación contiene exactamente los 340 UUID esperados, sin duplicados, faltantes ni adicionales. La comparación de los 158 campos de cada registro entre los Parquet y BigQuery produjo cero diferencias en 53.720 valores. Los 340 documentos archivados conservaron sus huellas MD5 iniciales.

Se verificaron seis journals de carga y cinco trabajos remotos exitosos, con 910 inserciones acumuladas en tres tablas de prueba. Esta última cifra incluye copias de los mismos estudios destinadas a comprobar escenarios alternativos y no representa 910 estudios distintos.

Las 13 categorías de validación funcional del seguimiento de E28 fueron satisfactorias. El cierre incluyó la consolidación de evidencias, la documentación y la eliminación autorizada y verificada del entorno temporal. No se han demostrado defectos funcionales bloqueantes en los escenarios ensayados. Persisten hallazgos de calidad de extracción RTF y de visibilidad operativa que requieren seguimiento. La validación técnica no acredita la exactitud clínica de todos los campos ni constituye autorización de despliegue.

## 2. Objetivo y alcance

Verificar con datos reales el funcionamiento del código integrado antes de su promoción a producción, con especial atención a la integridad, trazabilidad, idempotencia y recuperación de los procesos.

El alcance incluye el flujo PSG `1_extract → 2_transform → 3_load`, la auditoría, el orquestador y sus estados persistentes. No incluye la validación clínica exhaustiva de los documentos, el flujo XPAP, la ejecución programada en producción ni una prueba de capacidad a escala histórica.

## 3. Entorno utilizado durante la validación

| Elemento | Configuración utilizada |
|---|---|
| Código | Copia aislada del commit `1853c66` de la rama de integración |
| Directorio WSL | `/home/rom/psg_e28` |
| Directorio documental Windows | `C:\psg_e28` (`/mnt/c/psg_e28` desde WSL) |
| Python | Entorno virtual existente en `/home/rom/obsino/clisueno/.venv` |
| Proyecto BigQuery | `observatorio-ino-1` |
| Dataset aislado | `pt07_validation` |
| Ubicación BigQuery | `us-central1` |
| Tablas | `pt07_psg`, `pt07_psg_partial`, `pt07_psg_recovery` |
| Cuenta de servicio temporal | `obsino-psg-e28@observatorio-ino-1.iam.gserviceaccount.com` |
| Permisos temporales | BigQuery Job User en proyecto; BigQuery Data Editor en dataset de prueba |
| Modalidad de escritura | `WRITE_APPEND` |
| Esquema de carga | 158 campos |
| Formato intermedio | Parquet |

Se reutilizó el entorno virtual existente y se adaptó la configuración YAML de la copia aislada para dirigir las cargas exclusivamente al dataset de validación. Se utilizaron rutas explícitas de entrada, archivado y montaje. La cuenta temporal se autenticó correctamente; una comprobación de acceso a metadatos de una tabla de producción fue denegada. Esta comprobación no equivale a una auditoría exhaustiva de IAM.

No se realizaron cargas en tablas de producción. Los originales de producción se mantuvieron separados de las copias de prueba. El entorno temporal albergó las copias de prueba y fue eliminado al cierre, según el registro de limpieza de la sección 14.

## 4. Muestra e inventarios independientes

| Lote | DOC | RTF | Total | UUID únicos |
|---|---:|---:|---:|---:|
| Inicial | 201 | 84 | 285 | 285 |
| Segundo | 41 | 14 | 55 | 55 |
| Total | 242 | 98 | 340 | 340 |

Los inventarios se generaron antes de ejecutar cada lote, calculando MD5 sobre el contenido binario de cada documento. Se comprobó la ausencia de duplicados internos y de coincidencias entre ambos lotes.

Para la prueba de repetición documental se seleccionaron adicionalmente cinco DOC y cinco RTF del primer lote archivado, se copiaron con nombres distintos y se verificó que sus MD5 coincidieran con los del inventario inicial. No forman parte de los 340 documentos únicos adicionales.

## 5. Ejecución integral

### 5.1. Resultados por lote

| Indicador | Lote inicial | Segundo lote |
|---|---:|---:|
| Documentos encontrados | 285 | 55 |
| Documentos extraídos y registrados | 285 | 55 |
| Documentos rechazados | 0 | 0 |
| Duplicados | 0 | 0 |
| Fallos de archivado | 0 | 0 |
| Filas transformadas | 285 | 55 |
| Registros recibidos por carga | 285 | 55 |
| Omitidos | 0 | 0 |
| Enviados | 285 | 55 |
| Insertados | 285 | 55 |
| Intentos por etapa | 1 | 1 |
| Estado de auditoría | ADVERTENCIA | OK |
| Estado global | WARNING | OK |

El primer lote presentó una advertencia por calidad, sin impedir la carga. El segundo finalizó sin advertencias globales. El CSV de extracción tiene 159 columnas y el Parquet y la tabla de destino tienen 158.

### 5.2. Tiempos reportados

| Etapa | Lote inicial (s) | Segundo lote (s) |
|---|---:|---:|
| Extracción y auditoría | 140,121 | 22,218 |
| Transformación | 1,710 | 1,397 |
| Carga | 11,464 | 10,709 |
| Total del orquestador | 153,411 | 34,408 |

Son tiempos reportados por la instrumentación de las ejecuciones, no una prueba de rendimiento controlada. Los intervalos de reloj de las marcas UTC no coinciden exactamente con los tiempos transcurridos reportados; no se investigó la causa. No procede extrapolar estos resultados a grandes volúmenes sin pruebas adicionales.

## 6. Auditoría y calidad del primer lote

### 6.1. Verificación independiente en BigQuery

| Indicador | Resultado |
|---|---:|
| Registros | 285 |
| UUID únicos | 285 |
| UUID nulos | 0 |
| Identificaciones nulas | 1 |
| Fechas nulas | 0 |
| Completitud nula | 0 |
| Registros con incidencias | 1 |
| Fecha mínima de estudio | 2024-01-02 |
| Fecha máxima de estudio | 2024-03-31 |
| Completitud mínima | 28,68 % |
| Completitud media | 97,24 % |
| Completitud máxima | 100 % |

La auditoría informó 14 controles OK, una advertencia y ningún error; la unicidad histórica externa no fue evaluada por esa auditoría. Las comprobaciones independientes posteriores sí verificaron la unicidad en las tablas de prueba.

### 6.2. Tratamiento de incidencias (E18)

Se comprobó que el registro sin identificación se conservó con `pte_id` nulo y con la incidencia JSON correspondiente, sin rechazo del registro:

```json
[{"campo":"pte_id","valor_original":"","error":"identificador_ausente","accion":"conservar_null"}]
```

No se detectaron valores numéricos inválidos en la auditoría del primer lote. Esto no equivale a una comprobación de plausibilidad clínica de todos los valores.

### 6.3. Completitud por formato

En el primer lote la mediana y el máximo DOC fueron 100 %, mientras que en RTF fueron 96,12 %. Se observó ausencia sistemática de cinco campos en los 84 RTF, frente a presencia en 200 de los 201 DOC:

- `evresp_ac_duracion_max_s`
- `evresp_ao_duracion_max_s`
- `evresp_am_duracion_max_s`
- `evresp_ah_duracion_max_s`
- `oxi_indice_desat_despierto_evhora`

Otro campo, `evresp_hip_duracion_max_s`, estaba presente en 81 de 84 RTF. La ausencia de los cinco campos es compatible con el techo de completitud observado (124/129), pero no demuestra su causa. Se requiere contrastar documentos fuente y reglas de aplicabilidad y extracción antes de modificar el extractor o el denominador de completitud.

## 7. Integridad y equivalencia de datos

| Comprobación | Resultado observado |
|---|---|
| Inventario inicial frente a BigQuery | 285/285 UUID coincidentes; cero faltantes, adicionales y duplicados |
| CSV inicial → Parquet | Reejecución en memoria de la transformación; igualdad exacta de tipos y valores en 285 filas y 158 columnas |
| Parquet inicial → BigQuery | 45.030 valores comparados; cero diferencias |
| Unión de inventarios frente a BigQuery | 340/340 UUID coincidentes; cero faltantes, adicionales y duplicados |
| Parquet de ambos lotes → BigQuery | 53.720 valores comparados; cero diferencias |
| Carga integral frente a incremental | Cero diferencias bidireccionales en los 158 campos de 285 registros |
| Carga integral frente a recuperación | Cero diferencias bidireccionales en los 158 campos de 285 registros |

Para comparar Parquet con BigQuery se utilizó la conversión Arrow del cliente BigQuery, de manera que las representaciones de tipos y nulos fueran comparables. La igualdad se comprobó por UUID y por campo, sin exponer valores clínicos en la salida.

La repetición en memoria de la transformación se realizó explícitamente para el primer lote. Para el segundo se comprobó la integridad de sus artefactos y la equivalencia Parquet–BigQuery acumulada; no consta una repetición independiente CSV–Parquet específica del segundo lote.

## 8. Idempotencia y deduplicación

### 8.1. Reanudación de ejecución completada

Se reanudó la ejecución inicial mediante `--resume`. El estado `WARNING`, los tres intentos unitarios, el Job ID original y los 285 registros insertados permanecieron inalterados. BigQuery confirmó un único trabajo de carga para esa tabla antes de incorporar el segundo lote.

### 8.2. Lote vacío

Se ejecutó el orquestador sobre el directorio de entrada del primer lote, ya vacío. Se encontraron cero documentos; extracción y auditoría finalizaron OK, transformación y carga quedaron `SKIPPED`, sin Job ID ni errores. Estado global `EMPTY`; duración reportada 0,404 s. La comprobación remota posterior no identificó cargas adicionales.

### 8.3. Deduplicación parcial y total en carga

Se generaron tres CSV derivados del lote inicial y sus correspondientes Parquet. Las cargas se efectuaron sobre la tabla aislada `pt07_psg_partial`.

| Escenario | Recibidos | Omitidos | Enviados | Insertados | Acumulado |
|---|---:|---:|---:|---:|---:|
| Subconjunto inicial | 142 | 0 | 142 | 142 | 142 |
| Lote completo | 285 | 142 | 143 | 143 | 285 |
| Repetición completa | 285 | 285 | 0 | 0 | 285 |
| Total | 712 | 427 | 285 | 285 | 285 |

La tabla final contiene los mismos 285 UUID y exactamente los mismos valores que la tabla principal antes del segundo lote. BigQuery registró únicamente dos trabajos de carga. El journal de la repetición completa terminó `LOADED` sin Job ID y sin inserciones.

### 8.4. Repetición documental

Se procesaron diez copias con nombres y rutas distintos, pero con MD5 conocidos. El extractor encontró diez documentos válidos, detectó diez duplicados, extrajo cero registros y no presentó rechazos ni fallos de archivado. Auditoría OK, transformación y carga `SKIPPED`, estado global `EMPTY`; duración reportada 6,50 s. No se generaron trabajos remotos adicionales.

Una ejecución anterior de esta prueba se detuvo con `ValueError: Directorio operativo no accesible` porque todavía no existía el directorio de entrada. No se ejecutó ninguna etapa. La preparación correcta de la muestra permitió repetir la prueba satisfactoriamente sin modificar el código. Se conserva como evidencia de validación preventiva de rutas, no como defecto de deduplicación.

## 9. Recuperación ante interrupción (E26)

Se simuló la terminación abrupta del cargador después de que BigQuery completara la inserción y antes de que el proceso registrara localmente su confirmación. La simulación se realizó mediante modificación temporal del comportamiento del cliente en memoria, sin cambiar el código del repositorio, y con salida deliberada `77`.

| Control | Antes de recuperar | Después de recuperar |
|---|---|---|
| Estado local | SUBMITTED | LOADED |
| Estado remoto | DONE | DONE |
| Intento | 1 | 1 |
| Recibidos / enviados | 285 / 285 | 285 / 285 |
| Inserciones confirmadas localmente | 0 | 285 |
| Job ID | Original | Mismo Job ID |
| Parquet de entrada | Presente | Retirado |
| Parquet `_loaded` | No confirmado | Presente |

La comprobación remota independiente acreditó 285 registros, 285 UUID únicos, cero UUID nulos, cero diferencias de contenido frente a la carga original y un único trabajo remoto exitoso. Se confirma que el cargador recupera el trabajo existente sin repetir la inserción en este escenario específico.

No se ensayaron aquí todos los posibles puntos de interrupción de extracción, transformación, archivado, red o fallos concurrentes. La prueba no debe interpretarse como garantía universal frente a cualquier tipo de fallo.

## 10. Integridad física y trazabilidad

### 10.1. Documentos archivados

Se recalcularon los MD5 de los documentos presentes en ambos directorios de archivado y se compararon como multiconjuntos con los inventarios iniciales.

| Lote | Esperados | Encontrados | Faltantes | Adicionales |
|---|---:|---:|---:|---:|
| Inicial | 285 | 285 | 0 | 0 |
| Segundo | 55 | 55 | 0 | 0 |
| Total | 340 | 340 | 0 | 0 |

La coincidencia de huellas demuestra la integridad binaria observada durante el archivado. No se incluyen huellas individuales de documentos en este informe.

### 10.2. Artefactos CSV y Parquet

Se recalcularon las huellas SHA-256 y se contrastaron con los digests registrados en los journals de ejecución. Las seis comprobaciones fueron satisfactorias; corresponden a cuatro archivos físicos, pues el Parquet archivado se contrasta con los digests de transformación y carga.

| Lote | Artefacto | SHA-256 |
|---|---|---|
| Inicial | CSV | `3b464dcca8a16d85915dacbaefed88c3f311cdd6a3999e5e81a88b3918c7ace3` |
| Inicial | Parquet | `9c1aa2c5240255ec9bcf33d3ad170d95e9d9b6cec97dcb44fdeaa0f4985e93ca` |
| Segundo | CSV | `78db59d4e4f8bbe145e0597265fb224a5751f9028f995afb2a8c40f6ee4ae4a6` |
| Segundo | Parquet | `71f77eeaaaf2ebc8b86591d8d11ea49d471570e893b5a70c71174ee12f3fb876` |

### 10.3. Journals y trabajos remotos

Se verificaron seis journals en estado `LOADED`. Cinco contenían Job ID y uno correspondía a una carga totalmente omitida. Para cada trabajo se recalculó su identificador determinista a partir del estado local y se verificaron directamente en BigQuery el estado `DONE`, la ausencia de errores, el destino, `WRITE_APPEND` y la igualdad entre filas enviadas, insertadas y reportadas por el trabajo.

| Tabla | Trabajos | Inserciones | Errores |
|---|---:|---:|---:|
| `pt07_psg` | 2 | 340 | 0 |
| `pt07_psg_partial` | 2 | 285 | 0 |
| `pt07_psg_recovery` | 1 | 285 | 0 |
| Total | 5 | 910 | 0 |

La consulta independiente a `INFORMATION_SCHEMA.JOBS_BY_PROJECT`, filtrada por cuenta de servicio, tipo LOAD y dataset de prueba, confirmó exactamente cinco trabajos exitosos. No se identificaron cargas adicionales por reanudación, lote vacío, repetición total o repetición documental.

## 11. Referencias de ejecución y evidencias

### 11.1. Ejecuciones del orquestador

| Escenario | Run ID | Estado |
|---|---|---|
| Lote inicial y reanudación | `20261128T191450_7e65889c4a324efab2bf5e5434aa5813` | WARNING |
| Lote vacío | `20261128T192613_4961bdb2ed92430cb8878f33c814cc2e` | EMPTY |
| Segundo lote | `20261128T194425_c259b70163324c73b64897e854868165` | OK |
| Ruta de repetición inexistente | `20261128T194906_b6f261bd3cb4466fa9656d4e1af4600a` | ERROR preventivo |
| Repetición documental | `20261128T195134_0176768b6a424542874354b9c462dea8` | EMPTY |

### 11.2. Trabajos BigQuery

| Escenario | Job ID |
|---|---|
| Lote inicial | `psg_3b43919432fe3297677e31fc2520f102c865f18c72baf182306e7c1a00f7ffb0` |
| Subconjunto | `psg_72770fb951ae715496a30700776dce4f92bcdf7fa5e13a2b38583c101db8cae5` |
| Carga completa incremental | `psg_80ffb541f491d699ae0251efc64f5b96387d24f570dfae452ada515b6b421482` |
| Recuperación | `psg_546fe7909073a2ee54478ce3227ede5e03efb01b13f117837de79993166a5ae2` |
| Segundo lote | `psg_1fdb4937433855dcd58dc1c7ad9a7dfc25ca4e0d7dfad3f1ee0b29bde4fdc2f1` |

### 11.3. Evidencias temporales de origen

Rutas relativas a `/home/rom/psg_e28`:

- `evidence/input_manifest.json`, `evidence/input_manifest_day2.json`, `evidence/input_manifest_repeat.json`: inventarios independientes.
- `staging/psg_runs/<run_id>/run.json`: estados de ejecución y referencias a logs.
- `logs/extract_psg_2026-11-28_20-14-51_auditoria.md` y `logs/extract_psg_2026-11-28_20-44-26_auditoria.md`: auditorías de los dos lotes.
- `logs/extract_psg_2026-11-28_20-26-14_auditoria.md` y `logs/extract_psg_2026-11-28_20-51-35_auditoria.md`: auditorías de lote vacío y repetición documental.
- `evidence/subset-load.json`, `evidence/combined-load.json`, `evidence/repeat-load.json`, `evidence/recovery-load.json`: resultados de cargas manuales.
- `evidence/interrupt-before-resume.json`: copia del journal anterior a la recuperación.
- `staging/*.load-state.json`: seis journals finales de carga.

Estas referencias identifican las evidencias utilizadas durante la validación. No implican que deban incorporarse al repositorio ni que sigan disponibles tras la limpieza. Los inventarios, logs y journals originales pueden contener nombres de pacientes, rutas e identificadores; no deben publicarse sin revisión y minimización. El presente informe conserva los resultados agregados y referencias técnicas sin reproducir esos datos.

## 12. Matriz de aceptación funcional

| N.º | Control | Resultado |
|---:|---|---|
| 1 | Preparación del entorno aislado | Satisfactorio |
| 2 | Primera ejecución integral | Satisfactorio, con advertencia de calidad |
| 3 | Conciliación de cantidades | Satisfactorio |
| 4 | Auditoría de extracción | Satisfactorio, con advertencia documentada |
| 5 | Verificación independiente en BigQuery | Satisfactorio |
| 6 | Tratamiento de incidencias | Satisfactorio |
| 7 | Conciliación individual de UUID | Satisfactorio |
| 8 | Equivalencia CSV–Parquet–BigQuery | Satisfactorio en el alcance descrito en §7 |
| 9 | Reanudación de ejecución confirmada | Satisfactorio |
| 10 | Lote vacío | Satisfactorio |
| 11 | Repetición parcial y total de carga | Satisfactorio |
| 12 | Recuperación ante interrupción | Satisfactorio para el escenario simulado |
| 13 | Segundo lote diario y repetición documental | Satisfactorio |
| | **Total funcional al cierre** | **13 de 13 satisfactorios** |

La documentación, la consolidación de evidencias y la limpieza se registran por separado en la sección 14.

Controles complementarios: integridad física de 340 documentos, seis verificaciones SHA-256 y conciliación de seis journals con cinco trabajos remotos, todos satisfactorios.

## 13. Hallazgos, limitaciones y acciones recomendadas

| Hallazgo | Evaluación | Acción recomendada |
|---|---|---|
| Cinco campos sistemáticamente ausentes en RTF | Causa no determinada; posible problema de extracción o aplicabilidad | Contrastar originales y reglas antes de modificar código o completitud |
| Falta de progreso visible durante ejecución del orquestador | Oportunidad de mejora de operabilidad; los logs existen | Evaluar mensajes breves por etapa sin exponer datos personales |
| Identificación ausente en un documento | Incidencia de calidad gestionada conforme a E18 | Mantener trazabilidad y seguimiento de calidad |
| Ruta inexistente en primera prueba de repetición | Validación preventiva correcta | Mantener controles de entrada; documentar preparación de muestras |
| Diferencia entre tiempos reportados y marcas de reloj | No investigada | Revisar instrumentación si resulta relevante para medición de rendimiento |

No se ha efectuado una comparación clínica exhaustiva contra los informes originales ni una comparación histórica con una población equivalente. La evidencia corresponde a la muestra y al código ensayados; no permite garantizar resultados idénticos en toda la población histórica ni certificar la disponibilidad de todos los campos RTF.

La prueba del segundo lote reproduce una nueva llegada documental, pero no una ejecución automática programada en días distintos. La programación operativa pertenece a una evolución posterior. La recuperación se verificó específicamente ante pérdida de confirmación local de una carga exitosa.

## 14. Registro de cierre y limpieza

La limpieza fue un criterio obligatorio de cierre. Se ejecutó el 28/11/2026 con autorización expresa, una vez consolidadas las evidencias permitidas. El operador confirmó la eliminación de los recursos remotos y la verificación final del entorno local fue satisfactoria.

| Recurso temporal | Acción ejecutada | Verificación al cierre |
|---|---|---|
| Clave de autenticación de Google Cloud | Eliminación de la clave de prueba | Confirmada por el operador |
| IAM de proyecto y dataset | Retirada de los permisos específicos de E28 | Confirmada por el operador |
| Cuenta de servicio `obsino-psg-e28` | Eliminación de la cuenta temporal | Confirmada por el operador |
| Dataset `observatorio-ino-1.pt07_validation` | Eliminación del dataset de prueba y sus tres tablas | Confirmada por el operador |
| `C:\psg_e28` | Eliminación de las copias y directorios de prueba | Verificación local satisfactoria |
| `/home/rom/psg_e28` | Eliminación de la copia de código, los artefactos y la credencial local | Verificación local satisfactoria |

Se conservaron los originales de producción, el repositorio principal, su entorno virtual y la documentación técnica. La confirmación de eliminación en BigQuery se refiere a la eliminación lógica. La eliminación física inmediata y los plazos de retención o recuperación del proveedor quedan fuera de la verificación.

| Hito de aceptación y cierre | Fecha o evidencia | Estado |
|---|---|---|
| Validación funcional | 13 de 13 controles satisfactorios (§12) | Completada |
| Documentación de resultados y consolidación de evidencias | Informe incorporado al repositorio y cierre formal del 28/11/2026 | Completadas |
| Autorización de limpieza | Autorización expresa registrada en el cierre formal | Confirmada |
| Eliminación y verificación del entorno temporal | Confirmación remota del operador y verificación local satisfactoria | Completadas |
| Aceptación formal de E28 | 28/11/2026 | Completada |

## 15. Conclusión y situación del proyecto

La validación operativa de E28 es satisfactoria para los escenarios ejecutados. El pipeline preservó los 340 documentos y sus registros, mantuvo la equivalencia de datos entre artefactos y destino, evitó cargas duplicadas y recuperó correctamente una carga remota cuya confirmación local se perdió.

E28 quedó completada el 28/11/2026 tras las 13 validaciones satisfactorias, la consolidación de evidencias, la documentación y la limpieza autorizada y verificada. Los hallazgos y las limitaciones de la sección 13 permanecen como antecedentes para el seguimiento. La promoción a producción requiere los controles y autorizaciones de E30.

Antes del cierre formal se contabilizaban 28 de 36 evoluciones completadas (77,78 %). Con E28 cerrada, el progreso vigente es de **29 de 36 evoluciones completadas (80,56 %)**, seis pendientes y E24 diferida como deuda técnica. **PT07 tiene 2 de 4 evoluciones completadas** (E27 y E28). E29 sigue en curso y E30 permanece pendiente.

---

**Base documental:** resultados de terminal, estados JSON y consultas BigQuery compartidos durante la sesión de validación del 28 de noviembre de 2026, junto con el contexto técnico de preparación de E28. El informe sintetiza evidencias comunicadas por el operador; no constituye una nueva ejecución ni una inspección directa independiente del entorno DEV por parte del redactor.

## Cierre formal de E28 — 28/11/2026

Se completaron satisfactoriamente las 13 validaciones funcionales y la consolidación de las evidencias técnicas.

Previa autorización expresa, se eliminaron los siguientes recursos temporales:

- Clave de autenticación de Google Cloud.
- Permisos IAM específicos de E28.
- Dataset `observatorio-ino-1.pt07_validation`.
- Cuenta de servicio `obsino-psg-e28`.
- Directorio Windows `C:\psg_e28`.
- Directorio WSL `~/psg_e28`, incluida la credencial local.

La eliminación de los recursos remotos fue confirmada por el operador. La verificación final del entorno local fue satisfactoria.

Se conservan el repositorio principal, su entorno virtual, la documentación técnica y los documentos originales de producción.

**Estado final de E28: COMPLETADO.**

Los hallazgos no bloqueantes y las limitaciones de la validación clínica permanecen documentados para su seguimiento posterior.
