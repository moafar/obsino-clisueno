# v6.3.0 — Disponibilidad diaria de estudios PSG (E32)

**Fecha de preparación, promoción y despliegue:** 2026-12-20. **Estado:** MINOR promovida a `main` mediante [PR #17](https://github.com/moafar/obsino-clisueno/pull/17) y desplegada con autorización en PRD mediante fast-forward al commit `b1e0fac98498d3625aa1ec01058427ad1a8d4387`, sobre el código validado `7e9d2e020bf9345020391f79112ddde6cb9578da`. No se ha creado etiqueta ni release.

- Añade `scripts/psg_availability.py`: consulta BigQuery de los 30 días completos anteriores según America/Bogota, incluidos ceros confirmados, con marca temporal de consulta y UPSERT atómico conciliado en `obsino.audit.psg_daily_availability`. No representa nuevas inserciones del ETL; no modifica datos clínicos ni `audit.load_control`.
- Refresco posterior a OK, EMPTY y WARNING, independiente del resultado del supervisor y de la auditoría. CLI manual sin repetir cargas. Conserva la última fotografía válida ante fallo y no sobrescribe una más reciente. Opt-in `availability_enabled=true` en el archivo de configuración local existente; no requiere nuevos paquetes, credenciales ni cambios del programador Windows.
- Monitor Obsino adaptado y fotografía inicial conciliada por el operador: 30 días, 335 estudios, seis ceros; PostgreSQL y Metabase verificados. Permisos limitados de escritura concedidos y documentados en mineriaino (SELECT, INSERT, UPDATE de recuento y timestamp, sin UPDATE de fecha ni DELETE).
- Evidencias del candidato comunicadas por el operador: DEV `pip check` OK y 222/222 pruebas (86 extracción, 22 transformación, 36 carga, 78 scripts); BigQuery real 20/12 19:26:34.501746 UTC, 30 días y 335 estudios; PostgreSQL local DEV con datos sintéticos, inserción, idempotencia, conciliación y protección contra fotografía anterior, ROLLBACK verificado. TERMINAL/WSL1 aislado: consulta real BigQuery 19:36:06.141068 UTC, 30 días y 335 estudios; módulo real con túnel y passfile productivos, dos escrituras dentro de transacción revertida y tabla intacta verificada. Evidencia conservada por el operador y clon temporal eliminado. No se repitió la prueba desatendida ya acreditada para v6.2.0; el nuevo refresco aún no se ha ejecutado por la tarea productiva.
- Despliegue productivo comunicado por el operador: marcador v6.3.0, `pip check` OK, 78/78 pruebas de scripts WSL1 (31,840 s). Activación autorizada de `availability_enabled=true` con permisos 0600 conservados. CLI manual de disponibilidad OK, 30 días y 335 estudios; conciliación SQL en mineriaino confirmó 20/11–19/12, 30 fechas, 335 estudios, seis días con cero y marca temporal 2026-12-20 14:48:05.972715-05 (19:48:05.972715 UTC). Sin ejecución ni carga clínica en esta validación.
- E32 permanece abierta (31/36). Validar la primera ejecución programada, la réplica y renovación efectiva de la fotografía en Metabase, además de recuperación, ejecuciones omitidas y alertas diferidas. [Diseño y evidencias](docs/e32_disponibilidad_psg.md).

---

# v6.2.0 — Auditoría centralizada PostgreSQL (E32)

**Fecha de preparación, promoción y despliegue:** 2026-12-20. **Estado:** MINOR promovida a `main` mediante [PR #16](https://github.com/moafar/obsino-clisueno/pull/16) y desplegada con autorización en PRD por fast-forward al commit de fusión `83ce0fd73703fb2490cd7401c962e9433d540e78`, desde el desarrollo `5979172c017f05cd4d02e556e10341bc907f6789`. No se ha creado etiqueta ni release.

- Réplica opcional de las bitácoras finalizadas del supervisor hacia `obsino.audit.load_control`, una fila por invocación, con SHA-256, inserción idempotente y comprobantes locales tras confirmación. Los fallos de réplica no modifican el resultado ETL ni repiten cargas BigQuery.
- Dependencia adicional opt-in Psycopg 3.3.6; configuración local excluida de Git y passfile privado, túnel SSH estricto. No se modifican contratos ni esquemas clínicos.
- Validación inicial local: 44/44 pruebas (21 nuevas y 23 existentes de supervisor/estado). Regresión integral DEV comunicada por el operador: 208/208 (86 extracción, 22 transformación, 36 carga y 64 scripts), `pip check` satisfactorio en entorno aislado. WSL1 TERMINAL: copia aislada del commit de desarrollo con Psycopg 3.3.6; el módulo real verificó túnel automatizado, passfile, inserción e idempotencia, con ROLLBACK verificado y sin filas sintéticas persistidas. Validación posterior del disparador Windows sin sesión iniciada: tarea temporal de solo lectura con el nuevo módulo, `LastTaskResult=0`, `NumberOfMissedRuns=0`; JSON OK de 16:58:59.827882 a 16:59:01.302339 UTC (20/12). Evidencia conservada y temporales retirados. E32 sigue abierta. [Diseño y validación](docs/e32_auditoria_postgres.md).
- Despliegue productivo comunicado por el operador: bloqueo disponible y fast-forward sin conflictos; instalación de Psycopg/psycopg-binary 3.3.6 bajo constraints, `pip check` OK, marcador v6.2.0 y 64/64 pruebas de scripts en WSL1 (33,211 s). Configuración local de auditoría activada con passfile 0600, excluida de Git y conexión verificada. La CLI de auditoría devolvió `PSG AUDIT OK: SQL=0; errores=0`; no acredita una fila de auditoría real. La tarea `OBSINO-PSG-Diario` mantiene su primera ejecución el 21/12/2026 a las 03:00 Colombia; resultado 267011 y ninguna ejecución previa. Pendiente verificar primera ejecución productiva, conciliación con PostgreSQL, monitor, ejecuciones omitidas y recuperación operativa; alertas y política SSH específica diferidas. No hubo nueva carga clínica durante el despliegue.

---

# v6.1.0 — Operación diaria PSG y registro de eventos

**Fecha de preparación y promoción:** 2026-12-20. **Estado:** MINOR promovida a `main` mediante [PR #15](https://github.com/moafar/obsino-clisueno/pull/15), commit de fusión `cb945ba5c664bebe7e379b955c010d2464823607`, verificado en GitHub. PRD sincronizada por fast-forward el 20/12/2026 en `9ab77ec62b8679f51fddeab9a400ab20f9de3df5`, con `pip check` y 43/43 pruebas sintéticas de scripts en WSL1 satisfactorias. Tarea productiva registrada inicialmente deshabilitada; posteriormente habilitada con autorización el 20/12, primera ejecución prevista el 21/12 a las 03:00 Colombia, aún no verificada. No se creó etiqueta ni release.

- Añade `scripts/run_psg_daily.py`: selección del mes anterior y actual según America/Bogota, exclusión compartida con tareas manuales y reanudación conservadora de lotes automáticos con identidad reservada. Máximo tres reanudaciones por lote y esperas de 5, 15 y 30 minutos. No reintenta indiscriminadamente errores de integridad; no reemplaza datos ni artefactos.
- Añade bitácora diaria persistente y atómica en `logs/psg_daily/`, excluida de Git, con estado, recuentos, job_id, tiempos, versión, eventos de recuperación y motivos codificados; conserva los logs por lote existentes. Añade parámetro compatible `--execution-id` al orquestador PSG.
- Añade instalador de tarea Windows que registra inicialmente deshabilitada, a las 03:00 Colombia, con políticas de inicio cuando vuelva a estar disponible y exclusión de instancias. La contraseña de la cuenta Windows se solicita sin eco en PowerShell nativo; no se guarda en Git.
- Validación DEV comunicada por el responsable: `pip check` satisfactorio, Python 3.12.3, 187/187 pruebas (86 extracción, 22 transformación, 36 carga simulada, 43 scripts) tras crear staging/logs en el worktree nuevo. En WSL2 se comprobaron dos lotes vacíos mediante ejecución manual y otra programada a las 12:19:05 hora España, con auditorías OK, bitácora EMPTY, código 0 y sin trabajos BigQuery. La tarea de prueba interactiva se retiró. La modalidad con sesión cerrada no se verificó: la cuenta DEV no disponía de contraseña recordada. La sintaxis del instalador actualizado se comprobó en PowerShell de DEV (`Sintaxis PowerShell: OK`); en ese momento faltaba la validación funcional en Windows Server 2019/WSL1.
- Validación en servidor PRD comunicada por el operador: 43/43 pruebas de scripts (41,214 s). En un entorno aislado, ejecución manual y disparo temporal con `LogonType=Password` y sesión Windows cerrada: ambos EMPTY; el disparo del 20/12 a las 07:44 (Colombia) inició a las 12:44:27 UTC, dos lotes EMPTY, auditorías OK, cero filas, sin job_id, `LastTaskResult=0`, cero ejecuciones omitidas. Tarea temporal retirada; tarea definitiva `OBSINO-PSG-Diario` registrada deshabilitada a las 03:00 Colombia. No se procesaron documentos de producción ni se ejecutaron cargas reales.
- No cambia el esquema físico BigQuery, el contrato CSV/Parquet, las dependencias, el flujo manual ni XPAP. E32 sigue abierta: validación operativa de ejecuciones omitidas y recuperación ante incidentes, alertas por correo diferidas; ejecución productiva inicial aún no verificada. Ver [diseño y operación E32](docs/e32_operacion_diaria_psg.md).

---

# v6.0.2 — Archivado PSG con resolución de colisiones de nombre

**Fecha de preparación:** 2026-12-19. **Estado:** PATCH desplegado en PRD el 19/12/2026, commit `8af452087acc40dab3446af165ea3949d37d03ad`; 42/42 pruebas de archivado en WSL1 y lotes noviembre/diciembre conciliados según el operador. E30 cerrado el 20/12/2026.

- Ante un nombre de archivado ocupado por otro archivo regular, se conserva el destino original y se selecciona un nombre alternativo con sufijo `__<meta_uuid>` antes de persistir el journal. La auditoría informa la cantidad recuperada como advertencia no bloqueante.
- Se conserva la selección persistida para reintentos y recuperación; no se recalcula el MD5 ni se modifica la política existente de duplicados por UUID. No se elude la exclusión, el movimiento sin reemplazo ni las validaciones de evidencia. Un destino alternativo ocupado, una ruta no regular, una colisión concurrente posterior a la selección o un fallo de integridad/permiso requieren revisión.
- No cambia el contrato CSV/Parquet, el esquema BigQuery, la CLI ni las dependencias. Los journals históricos se mantienen; en PRD se debe verificar que no existan ejecuciones pendientes antes de sincronizar.
- Validación local: 165/165 pruebas (86 extracción, 22 transformación, 36 carga simulada y 21 scripts), con casos sintéticos de colisión, alternativa ocupada, enlaces, recuperación y auditoría. Linux/Python 3.12, pandas 2.3.3 y PyArrow 23.0.1; no se ensayó directamente DrvFs/WSL1 ni BigQuery real.

---

# v6.0.1 — Corrección de la calidad de fechas PSG

**Estado histórico:** PATCH aprobado en `integration/psg-evoluciones`; instalado en PRD antes del lote octubre del 19/12/2026 y sustituido por v6.0.2. La conciliación de 2023 se acreditó en E30 el 20/12/2026.

- Auditoría y transformación aplican el mismo criterio estricto de calendario. Las fechas de estudio inválidas o ausentes generan una advertencia y llegan a BigQuery como NULL con la incidencia y el valor original. Se conservan el CSV original y los controles técnicos bloqueantes.
- La corrección mantiene el contrato CSV y Parquet y el esquema físico de BigQuery. [Procedimiento para continuar desde el CSV de 2023](docs/pt07_validacion_despliegue.md#corrección-de-calidad-de-fechas-psg-tras-el-despliegue).
- La revisión funcional acreditó 161/161 pruebas en DEV, incluidas las regresiones PSG y XPAP y la carga simulada. E29 y E30 siguen abiertas.

---

# v6.0.0 — Contrato PSG tipado y operación recuperable

**Fecha de preparación:** 2026-11-29\
**Estado:** candidato MAJOR aprobado en `integration/psg-evoluciones`, preparado sobre el último commit publicado `4ce3560`. Durante E30 se desplegó **v6.0.0** (`9dbaef0`) en PRD, anteriormente en v5.0.1 (`710460c`). El responsable comunicó 159/159 pruebas satisfactorias.

## Cambios incluidos

- Extracción PSG con rutas documentales explícitas y disjuntas, auditoría integrada, motivos de rechazo trazables y completitud basada en 124 indicadores lógicos para DOC y 129 para RTF. Se conserva el CSV crudo de 159 campos y el UUID basado en el MD5 inicial del documento.
- Transformación tipada con normalización tolerante e incidencias en `meta_incidencias_calidad`, deduplicación por UUID y publicación atómica de Parquet con PyArrow/Snappy.
- Carga incremental con `WRITE_APPEND`, omisión de UUID existentes y conciliación de las filas insertadas. Orquestación mediante bloqueo compartido, estados persistentes y reanudación con verificación de artefactos y trabajos remotos.
- XPAP conserva su flujo XLSX. El contrato y las pruebas de compatibilidad histórica de v5.0.1 permanecen disponibles.

## Incompatibilidades y transición desde v5.0.1

- La salida intermedia PSG pasa de XLSX a Parquet. Actualizar consumidores y comandos de carga para usar el nuevo formato. Conservar los XLSX históricos y generar Parquet a partir de CSV compatibles verificados cuando haga falta una nueva carga.
- La salida tipada pasa de 157 a 158 columnas al añadir `meta_incidencias_calidad` como `STRING NULLABLE`. El operador confirmó la coincidencia exacta de los 158 campos del YAML candidato con el esquema físico productivo. El despliegue no requiere migración de esquema.
- Pasar `--input` y `--archive-dest` explícitos a las nuevas extracciones PSG y `--mount` al orquestador. Mantener origen y archivo disjuntos en el mismo dispositivo y staging y logs en el sistema de archivos Linux de WSL. En modo test, declarar las raíces protegidas con `--protected-root`.
- Conservar CSV históricos, artefactos y journals. Reconciliar lotes en curso y trabajos remotos inciertos antes del cambio. Los estados anteriores pueden carecer de evidencias exigidas por v6.0.0. Ante esa situación, revisar el lote antes de reanudarlo. La completitud por formato cambia de base y no implica recalcular históricos.

## Validación y estado

E27 verificó 156 pruebas. E28 completó sus 13 validaciones funcionales en un entorno aislado con 340 documentos únicos, con evidencias consolidadas y limpieza autorizada y verificada. E29 sigue pendiente de la resolución formal de PR #12 después de la promoción. E30 sigue abierta. Quedan pendientes el seguimiento del lote histórico de 2023 y la corrección de calidad de fechas. Los controles previos confirmados y el procedimiento de reversión constan en [PT07](docs/pt07_validacion_despliegue.md).

## Dependencias y compatibilidad de ejecución

- Instalar los tres archivos `requirements.txt` juntos con `-c constraints.txt`. Las 72 restricciones proceden del informe JSON del resolvedor de pip, con las dependencias residuales excluidas. Esta instalación fija las versiones probadas.
- En WSL1, la primera suite de carga con pandas 3.1.1 y PyArrow 26.0.1 registró 19 errores y 4 fallos de aserción, principalmente por el tipo Arrow `large_string`. Con pandas 2.3.3, PyArrow 23.0.1 y las demás restricciones se conserva el contrato Parquet estricto.
- El operador confirmó `pip check` y 159/159 pruebas en un entorno virtual limpio sobre Windows Server 2019 Standard (build 17763) con WSL1. La compatibilidad funcional observada cubre enlaces, sincronización, bloqueos y recuperación en los escenarios ensayados. La durabilidad ante cortes eléctricos y fallos del sistema operativo queda fuera de la evidencia.
- El 29/11/2026 el responsable aprobó WSL1 para producción con v6.0.0, en revisión de E04. La aprobación se limita a Windows Server 2019 Standard, build 17763, con WSL1, DrvFs/NTFS para originales y archivados, LXFS para repositorio, staging y estados, Python 3.12.3 y las 72 dependencias fijadas en `constraints.txt`. La aprobación del entorno no autoriza el despliegue.

---

# v5.0.1 -- Extracción PSG tolerante a secciones incompletas y evaluación de completitud

**Fecha de registro:** 2026-11-25
**Estado:** versión actual del código; etiqueta Git y publicación formal pendientes.

## Cambios incluidos

- El criterio de inclusión de estudios PSG basales se basa en el título del informe, excluyendo los informes DAM.
- Las secciones se procesan de forma independiente. Una tabla ausente, ambigua o ilegible deja vacíos los campos de esa sección, sin descartar los datos válidos de las demás.
- Se incorpora `meta_completitud_pct`, calculado como el porcentaje de los 152 campos de extracción no meta con valor presente. Los ceros explícitos cuentan como datos presentes. La métrica describe cobertura de campos, no exactitud clínica.
- El esquema de extracción pasa de 158 a **159 columnas** y el de transformación de 156 a **157 columnas**.
- Se sincronizan declaración, extracción, transformación, carga, pruebas y diccionario de datos PSG.

## Validación y compatibilidad

- 63 pruebas automatizadas superadas (44 de extracción, 10 de transformación y 9 de carga).
- Pruebas reales de extracción con un DOC, un RTF y un DOC anteriormente rechazado por una tabla de posición ilegible. En el último caso, la transformación preservó los nueve campos de posición nulos, el UUID y los indicadores recuperados.
- Los CSV PSG de 158 columnas de la versión anterior **no son directamente intercambiables** con los de 159 columnas de esta versión; no mezclarlos en un mismo procesamiento.
- La reextracción histórica completa y la adecuación del esquema de destino en BigQuery quedan pendientes. Esta entrada no implica su ejecución.

---

# v5.0.0 -- Rediseño del modelo de datos y del pipeline PSG

**Registro retrospectivo:** hito de desarrollo anterior a la incorporación de la completitud en v5.0.1.
**Estado:** no se acredita una publicación ni una etiqueta Git independiente de v5.0.0.

## Cambios incluidos

- Rediseño de la extracción de polisomnografías basales y estandarización de la nomenclatura canónica de los campos.
- Organización temática por secciones clínicas y prefijos de variables; eliminación de la nomenclatura legada `basal_`.
- Alineación de los contratos entre las capas `1_extract`, `2_transform` y `3_load`.
- Esquema de referencia de esta etapa: **158 columnas** en extracción y **156 columnas** en transformación, antes de añadir `meta_completitud_pct`.

---

# v4.1.2 -- Documentacion operativa y diagnostico tecnico

**Fecha:** 2026-11-23

## Resumen ejecutivo

Esta version incorpora documentacion adicional para hacer mas explicitas las convenciones de trabajo del proyecto y el contrato documental de los datos PSG. Tambien registra un diagnostico priorizado de deuda tecnica y una propuesta de refactorizacion incremental sobre la linea base v4.1.1.

## Cambios incluidos

### 1) Guia de trabajo para agentes

- Se agrega `Agents.md` con las convenciones generales del proyecto.
- Se documentan la estructura ETL, los flujos disponibles y las pautas basicas de ejecucion y validacion.
- Se refuerza el uso del entorno virtual y la alineacion entre declaraciones, transformacion y carga.

### 2) Diccionario de datos PSG

- Se agrega `docs/diccionario_datos_psg.md`.
- El documento describe el dominio, el flujo, el esquema y las reglas de calidad aplicables al dataset PSG.
- Se consolida la documentacion del contrato funcional y de datos para facilitar transformaciones, validaciones y cargas consistentes.

### 3) Diagnostico y propuesta de refactorizacion

- Se agrega `docs/refactoring-proposal.md` como base de revision tecnica posterior a v4.1.1.
- El documento prioriza hallazgos de rutas, configuracion, transformacion, integridad de identificadores, carga, estado operativo y mantenibilidad.
- Incluye propuestas y niveles de esfuerzo, riesgo e impacto sin presentar los cambios como implementados.

### 4) Versionado

- Se evoluciona el marcador de version de `v4.1.1` a `v4.1.2`.


# v4.1.1 -- Centralización de configuración y limpieza de trazas legacy

**Fecha:** 2026-03-29

## Resumen ejecutivo

Esta versión centraliza toda la configuración de los flujos ETL en archivos YAML únicos bajo `0_declarations/`, eliminando la dispersión de configuraciones previas en distintas carpetas del código. Además, se corrigen trazas y referencias legadas asociadas a la antigua generación de archivos unificados de output en la capa de extracción (`extract`).

## Cambios incluidos

### 1) Centralización de configuración
- Toda la configuración de los flujos (`psg`, `xpap`, etc.) se encuentra ahora exclusivamente en `0_declarations/{flow}.yaml`.
- Se eliminan los archivos de configuración YAML dispersos en subcarpetas de `1_extract`, `2_transform` y `3_load`.
- El código de cada capa consume la configuración centralizada, simplificando el mantenimiento y reduciendo errores por desincronización.

### 2) Limpieza de trazas legacy de output unificado
- Se eliminan referencias y fragmentos de código asociados a la antigua creación de archivos unificados de salida en `extract`.
- Se garantiza que la generación de archivos de salida sigue la convención actual por flow y timestamp, sin archivos "unificado.csv" ni rutas ambiguas.

### 3) Documentación y versionado
- Se actualizan los `README.md` global y locales para reflejar la centralización de configuración y la eliminación de artefactos legacy.
- Se actualiza el archivo marcador de versión a `v4.1.1` en la raíz del proyecto.
- Todo listo para crear el tag git `v4.1.1` y realizar el commit y push correspondientes.


# v4.1.0 -- Staging lineal, logging unificado y hardening de carga

**Fecha:** 2026-03-08

## Resumen ejecutivo

Esta versión consolida un flujo ETL lineal compartido por `staging/`, elimina artefactos legacy y refuerza validaciones operativas en `load`.

El objetivo principal es reducir errores por rutas dependientes de `cwd`, estandarizar convenciones entre capas y endurecer la seguridad de carga a BigQuery.

## Cambios incluidos

### 1) `1_extract`: rutas canónicas y salida por convención `extract_<flow>_<timestamp>.csv`

- `1_extract/commons/archivo_utils.py` define `REPO_ROOT` y usa rutas absolutas:
  - `OUTPUT_DIR -> <repo>/staging`
  - `PROCESSED_DIR -> <repo>/procesados`
- `1_extract/main.py` incorpora `--input` explícito (manteniendo compatibilidad posicional) y genera nombre de salida por flow/timestamp.
- Logging por flow: `extract_<flow>_YYYY-MM-DD_HH-MM-SS.log` en `logs/` de raíz.
- Se elimina dependencia implícita de `Path("output")` y `Path("procesados")` relativas al `cwd`.

### 2) `2_transform`: autodiscovery desde `staging/` y deduplicación por UUID

- `2_transform/psg/main.py` y `2_transform/xpap/main.py` dejan de usar `<flow>/input` y filtran entradas en `staging/` por prefijo `extract_<flow>_`.
- Salida por defecto cambia a sufijo `_transformed` en `staging/`.
- `2_transform/commons/engine/runner.py` agrega deduplicación de filas por columna `UUID` (keep first).
- `2_transform/commons/logging/logger.py` centraliza logs por flow: `transform_<flow>_YYYY-MM-DD_HH-MM-SS.log`.

### 3) `3_load`: autodiscovery seguro, validaciones tipadas y post-carga

- `3_load/main.py` permite ejecución sin `--input` usando autodiscovery del archivo más reciente `extract_<flow>_*_transformed` en `staging/`.
- Se restringe `--input` a rutas dentro de `staging/` y a la convención del flow.
- Se fortalece normalización tipada para preservar compatibilidad con `pyarrow` y BigQuery.
- Se mejora trazabilidad de duplicados en lote y contra BQ con detalle en log.
- Tras carga exitosa, el archivo se renombra/mueve en `staging/` con sufijo `_loaded`.
- Se agrega soporte explícito de lectura para entradas `.csv` y `.xlsx/.xls`.

### 4) Limpieza de legacy y documentación

- Se elimina `1_extract/procesados/.gitkeep` por quedar obsoleto.
- Se eliminan scripts legacy de subida directa a Sheets:
  - `1_extract/src/basal/subir_basal_stg.py`
  - `1_extract/src/xpap/subir_xpap_stg.py`
- Se actualiza documentación en raíz y por capa (`0_declarations`, `1_extract`, `2_transform`, `3_load`) para reflejar el handoff lineal por `staging/`.
- `.gitignore` se alinea para ignorar `staging/` y `procesados/` de raíz.

### 5) Dependencias

- `3_load/requirements.txt` incorpora `pandas-gbq>=0.26.1`.

---

# v4.0.5 -- Normalización de rutas determinísticas en extract

**Fecha:** 2026-03-08

## Resumen ejecutivo

Se normalizan rutas de `1_extract` para que no dependan del directorio de ejecución (`cwd`).
Con esto, la salida de datos y el archivado de procesados quedan siempre en rutas únicas a nivel repositorio.

## Cambios incluidos

### 1) Rutas determinísticas en `1_extract`

- `1_extract/commons/archivo_utils.py` define `REPO_ROOT` y usa rutas absolutas:
  - `OUTPUT_DIR -> <repo>/staging`
  - `PROCESSED_DIR -> <repo>/procesados`
- Logging centralizado en ruta canónica del proyecto:
  - `LOGS_DIR -> /home/rom/obsino/clisueno/logs`
- Se elimina dependencia implícita de `Path("output")` y `Path("procesados")` relativas al `cwd`.

### 2) Limpieza de estructura legacy

- Se elimina `1_extract/procesados/.gitkeep` por quedar obsoleto.
- La carpeta `1_extract/procesados/` deja de ser carpeta operativa.

### 3) Documentación

- Se actualiza `1_extract/README.md` para reflejar archivado en `procesados/` de la raíz del repo.

---

# v4.0.4 -- Sincronización de columnas calculadas de XPAP en transform/load

**Fecha:** 2026-03-04

## Resumen ejecutivo

Esta versión alinea el pipeline XPAP con la capa de categorización clínica ya presente en PSG, incorporando en `transform` las columnas derivadas `pte_grupo_edad` y `cat_*`, y sincronizando el contrato compartido para que `load` valide y cargue el esquema completo actualizado.

## Cambios incluidos

### 1) XPAP transform con columnas de categorización

- Se amplía `2_transform/xpap/core/transforms.py` para generar:
  - `pte_grupo_edad`
  - `cat_epworth`
  - `cat_efic_sueno`
  - `cat_indice_microalertamientos`
  - `cat_porc_sueno_rem`
  - `cat_porc_sueno_profundo`
  - `cat_iah`
- Se incorpora helper de escala de porcentaje para normalizar inputs en rango `[0,1]` o `[0,100]`.
- Se actualiza `FINAL_COLS` de XPAP para incluir dichas variables en el output final.

### 2) Contrato compartido XPAP sincronizado

- Se actualiza `0_declarations/xpap.yaml` (`schema.transform.output.columns`).
- `schema.load.input.columns` queda alineado automáticamente al mismo bloque (alias), garantizando compatibilidad de `3_load` con el nuevo esquema de 46 columnas.

### 3) Validación operativa

- Se valida ejecución de `extract --flow xpap` con `test_files`.
- Se valida `transform --flow xpap` sobre `unificado_xpap.csv` con salida `ready-to-load` y presencia efectiva de columnas nuevas.
- Se valida carga `load --flow xpap` usando el esquema actualizado.

---

# v4.0.3 -- Unificación por flow y habilitación operativa de XPAP

**Fecha:** 2026-03-02

## Resumen ejecutivo

Esta versión unifica la ejecución de las tres capas del ETL bajo el contrato `--flow`, corrige riesgos de operación por selección incorrecta de flujo y habilita el pipeline XPAP de extremo a extremo (extract -> transform -> load) con configuración declarativa dedicada.

El foco principal fue modernizar `1_extract` (componente más legacy) para alinearlo con el patrón de `flow` ya usado en `3_load`, y completar la implementación real de XPAP en `2_transform` y `3_load` a partir de las reglas históricas del script legado.

## Cambios incluidos

### 1) Unificación de ejecución por `--flow`

- `1_extract/main.py` ahora exige `--flow` y resuelve YAML por flujo (`config/<flow>.yaml`).
- `2_transform/main.py` consolida el despacho unificado por `--flow` y mantiene soporte de input por flag (`--input`) y posicional.
- `3_load/main.py` mantiene ejecución por `--flow` y se extiende con flow XPAP implementado.

### 2) Modernización de `1_extract` (legacy)

- Se elimina redundancia de `subflujos.activos`: los subflujos activos se infieren desde `subflujos.salida_unificada`.
- Se desacopla la activación de subflujos de hardcodes internos y se controla por YAML de flow.
- Se blinda configuración para evitar contaminación entre flows: prefijos solo aplican a subflujos activos del flow seleccionado.
- Se separan configuraciones:
  - `1_extract/config/psg.yaml` -> solo BASAL.
  - `1_extract/config/xpap.yaml` -> CPAP/BPAP.

### 3) Implementación real de XPAP en `2_transform`

- Se crea pipeline dedicado `2_transform/xpap/` con:
  - `main.py` (runner de flujo),
  - `config.yaml` (declarativo),
  - `core/transforms.py` (port de reglas legacy),
  - `core/__init__.py`.
- `2_transform/main.py` integra despacho real de `--flow xpap` (ya no scaffold).
- Se incorpora validación preventiva de coherencia input-flow:
  - si la ruta apunta a `xpap/input`, `--flow` debe ser `xpap` (análogamente para `psg`).
- Se añade confirmación al final del procesamiento mostrando ruta del archivo generado.

### 4) Contrato compartido y load XPAP

- Se crea contrato compartido `0_declarations/xpap.yaml` con:
  - `schema.transform.input.columns`,
  - `schema.transform.output.columns`,
  - `schema.load.input.columns` (alias del output de transform).
- Se agrega `3_load/config/xpap.yaml` con destino:
  - `dataset_id: clisueno`,
  - `table_id: tbl_xpap_prd`,
  - `uuid_field: xpap_uuid`,
  - `date_field: xpap_fecha_estudio`.
- `3_load/main.py` incorpora resolución de `--flow xpap` usando configuración fija por flow.

### 5) Ajustes de UX operativa y documentación

- Soporte de argumento posicional de input en runner unificado de transform.
- Mensajes de error más explícitos para desalineaciones de flow/input.
- Actualización de README de raíz y de capas para reflejar el contrato unificado por `--flow` y flujos disponibles.

## Validación operativa

- Se validó ejecución CLI de `extract`, `transform` y `load` con `--flow` en modo `dry-run` y ejecuciones reales controladas.
- `transform --flow xpap` ejecuta correctamente y genera salida esperada en `2_transform/xpap/output`.
- `load --flow xpap` recorre validaciones locales y autenticación; la carga final depende de existencia de la tabla destino en BigQuery.

## Nota de despliegue

- Para operación productiva de XPAP en `load`, la tabla `observatorio-ino-1.clisueno.tbl_xpap_prd` debe existir previamente en BigQuery con schema compatible con `0_declarations/xpap.yaml`.

---

# v4.0.2 -- Ajustes de versionado, rutas y contrato compartido

**Fecha:** 2026-03-02

## Resumen ejecutivo

Esta versión corrige y consolida el gobierno de versionado posterior a `v4.0.1`, y documenta ajustes operativos que mejoran portabilidad entre entornos.

Se elimina dependencia de rutas absolutas en configuración/ejecución del flujo ETL, reforzando resolución relativa al proyecto y consumo declarativo de contrato compartido.

## Cambios incluidos

### 1) Gobierno de versión

- Se actualiza el archivo marcador de versión en raíz a `v4.0.2`.
- Se mantiene el versionado exclusivamente en `CHANGELOG.md` (sin versión explícita en `README.md`).
- Se preserva la entrada histórica de `v4.0.1` sin sobrescribirla.

### 2) Eliminación de rutas absolutas (portabilidad)

- Se estandariza el uso de rutas relativas al proyecto en comandos y configuración operativa.
- `3_load/main.py` resuelve insumos con `BASE_DIR` + rutas relativas (`config`, `secrets`, `schema`, `input`).
- `2_transform` incorpora resolución por bases de búsqueda (`cwd`, raíz proyecto, raíz de capa) para config/input/output.

### 3) Contrato compartido y resolución declarativa de schema

- `3_load/config/psg.yaml` consume contrato desde `0_declarations/psg.yaml` vía `shared_schema_yaml_path`.
- `3_load` soporta selector declarativo `schema_path_in_yaml` (actual: `schema.load.input.columns`).
- `2_transform/psg/config.yaml` resuelve input/output schema desde el mismo contrato compartido en `0_declarations`.

### 4) Ajustes operativos de ejecución

- `3_load` mantiene ejecución por `--flow` y admite Excel por `--input` o argumento posicional.
- Se refuerza la documentación por capa (`0_declarations`, `2_transform`, `3_load`) alineando ejemplos y convención de rutas.

---

# v4.0.1 -- Orden de capas, contrato compartido y ajuste de versionado

**Fecha:** 2026-03-01

## Resumen ejecutivo

Esta versión consolida mejoras de claridad operativa y gobierno de configuración sin cambiar el comportamiento funcional del pipeline ETL.

Se ordenó la estructura raíz por secuencia de ejecución, se centralizó el contrato de schemas compartidos y se alineó la documentación/versionado con esa estructura.

---

## Cambios incluidos

### 1) Estructura de carpetas ordenada por flujo

Se renombraron carpetas raíz para reflejar explícitamente el orden operativo:

- `0_declarations/`
- `1_extract/`
- `2_transform/`
- `3_load/`

Con esto, la navegación del repositorio muestra de forma inmediata la secuencia esperada del proceso.

### 2) Contrato de schema compartido fuera de las capas

Se consolidó el contrato PSG en `0_declarations/psg.yaml` con secciones explícitas por capa:

- `schema.transform.input.columns`
- `schema.transform.output.columns`
- `schema.load.input.columns`

Además, se dejó explícita la equivalencia entre capas:

- `schema.load.input.columns` reutiliza el mismo bloque que `schema.transform.output.columns`.

### 3) Ajustes de configuración y ejecución

- `2_transform/psg/config.yaml` ahora consume input/output schema desde `0_declarations/psg.yaml`.
- `3_load/config/psg.yaml` consume `schema.load.input.columns` desde el mismo contrato compartido.
- `3_load/main.py` actualizó rutas internas para resolver configuración en la nueva estructura numerada.

### 4) Documentación y gobierno

- Se actualizaron README de raíz y por capa para reflejar nuevas rutas, comandos y convención de orden.
- Se ajustó `CHANGELOG.md` para mantener coherencia con nombres de carpetas actuales.
- Se actualiza archivo marcador de versión en raíz a `v4.0.1`.

---

# v4.0.0 -- Consolidación ETL en 3 capas y gobierno central del proyecto

**Fecha:** 2026-02-28

## Resumen ejecutivo

Esta versión marca una evolución mayor del proyecto: se pasó de un foco operativo concentrado en extracción (`extract`) a una arquitectura ETL completa con tres capas explícitas y desacopladas (`extract`, `transform`, `load`).

Además, se centralizó el gobierno documental y de versionado en la raíz del repositorio para que el control de cambios aplique al sistema completo y no a una sola capa.

---

## Decisiones de arquitectura tomadas

1. **Separación explícita por capas ETL**
  - Se formalizó la responsabilidad de cada capa:
    - `extract`: extracción y normalización inicial desde documentos fuente.
    - `transform`: transformación declarativa por pipeline (pipeline activo: `psg`).
    - `load`: carga manual a BigQuery con controles operativos.
  - Se evitó acoplar lógicas entre capas para mantener evolución independiente.

2. **Diseño compartido en `3_load` (sin multiplicar código por flujo)**
  - Se descartó replicar estructura por flujo cuando la lógica era la misma.
  - Se adoptó una sola implementación (`3_load/main.py`) con configuración declarativa por flujo en YAML.

3. **Despacho de configuración por flujo con rutas fijas**
  - Se implementó selección por CLI (`--flow`).
  - Cada flujo se resuelve a un YAML predefinido (sin ruta libre por parámetro), priorizando control operativo y reducción de errores de ejecución.

4. **Carga manual y confirmada para BigQuery**
  - Se eliminó el patrón HTTP/Cloud Function heredado para esta etapa.
  - La ejecución es manual por consola con impresión de configuración y confirmación explícita del operador antes de cargar.

5. **Centralización del versionado en la raíz del repositorio**
  - El `CHANGELOG` y el archivo marcador de versión se gestionan globalmente.
  - Se eliminó el manejo aislado de versión dentro de `extract`.

---

## Cambios funcionales relevantes

### A) Capa `load`

- Migración de lógica heredada a script manual integrado:
  - validación de duplicados dentro del lote.
  - validación de duplicados contra la tabla destino en BigQuery (modo `WRITE_APPEND`).
- Incorporación de configuración declarativa por YAML de flujo.
- Reestructuración de carpeta (`3_load` aplanada; se eliminó subcarpeta `uploader`).
- Estandarización de secretos: credenciales en `3_load/secrets/`.
- Eliminación de artefactos legacy (`bq_carga_manual.py` y enfoque HTTP para esta capa).

### B) Capa `transform`

- Unificación de documentación en un único README de capa.
- Eliminación de README duplicado dentro de `2_transform/psg` para evitar divergencias documentales.

### C) Capa `extract`

- Conserva su rol de capa de origen del pipeline.
- Se armonizó documentación para integrarse al modelo ETL completo.

### D) Gobierno documental del repositorio

- Creación/actualización de README global del proyecto con descripción de las tres capas.
- Armonización de README por capa (`1_extract`, `2_transform`, `3_load`) con estructura homogénea.

---

## Nueva arquitectura (alto nivel)

```text
clisueno/
  README.md
  CHANGELOG.md
  v4.0.0
  1_extract/
  2_transform/
  3_load/
   main.py
   config/
    psg.yaml
   secrets/
```

Flujo operativo:

1. `1_extract` genera dataset base.
2. `2_transform` aplica reglas declarativas y produce dataset estandarizado.
3. `3_load` valida y carga manualmente a BigQuery.

---

## Impacto / compatibilidad

- **Cambio mayor (`major`)** por reorganización estructural y operacional del proyecto.
- Se modifica el punto de gobierno de documentación/versionado (de subcapa a raíz).
- Para `load`, cambia el modelo de ejecución esperado a consola + YAML por flujo (`--flow`).

---

## Guía de operación de versión a partir de v4

- Registrar cambios del sistema completo en `CHANGELOG.md` (raíz).
- Actualizar el archivo marcador `vX.Y.Z` en raíz en cada liberación.
- Mantener los README de capa alineados con el README global.

---

# v3.3.1 -- Tagging de versionamiento
A partir de ahora se manejan las versiones con tags de Git

# v3.3.0 -- Alineación de scripts de extracción y de upload
**Fecha:** 2025-12-21

Archivos tocados:
- archivo_utils.py
- procesar_basal.py
- procesar_xpap.py
- subir_basal_stg.py
- subir_xpap_stg.py

## Novedades
1. En procesar_xxx.py: se inserta el marcado de versión de extracción; cada registro se marca al momento de extraer con fecha/hora. Se añaden `fuente`, `uuid` y `version_control` al retorno de cada función.
2. En subir_xxx_stg.py:
   - Se definen columnas y tipos de entrada acordes a la nueva exportación (`fuente`, `uuid`, `version_control`).
   - Se ajustan las columnas de salida en el `rename_map`.
   - Las variables porcentuales se normalizan a decimales (siempre suben como 0.xx).
   - Se reordenan columnas para dejar juntos datos calculados del paciente y los extraídos.

---
# v3.2.1 -- Robustez en hashing, prefijos y archivado

**Fecha:** 2025-12-21

## Novedades
1. **Hash determinista multiplataforma:** `generar_hash_archivo()` normaliza finales de línea (LF/CRLF) antes del MD5, evitando UUID distintos por diferencias de EOL entre Windows/Linux.  
2. **Prefijos compuestos consistentes:** Se estandariza el orden y concatenación de prefijos múltiples (ej. `bs_xp_cp_`) garantizando nombres únicos y legibles cuando un mismo archivo atraviesa más de dos pipelines.  
3. **Archivado resiliente con trazabilidad:** Al faltar `fecha_estudio`, el archivo se mueve a `procesados/sin_fecha/` y se registra en log la causa, sin abortar el lote.  
4. **Resumen operativo por mes:** Al final del pipeline se agrega un reporte de conteo de archivos archivados por `YYYY-MM` y totales sin fecha, visible en consola y log.  
5. **CLI y códigos de salida afinados:** `--dry-run` valida rutas y permisos sin mover archivos; fallos de movimiento retornan códigos específicos y nunca borran la entrada original.  
6. **Cobertura de pruebas ampliada:** Nuevos tests para hashing normalizado, prefijos múltiples, archivado con/sin fecha y fallos por permisos (se captura `PermissionError`, no se borra el original y queda registrado en log).

---
# v3.2.0 -- Deterministic processing & Archiving

**Fecha:** 2025-12-08

## Novedades

1. **UUID Determinista**:  
   Se implementó `generar_hash_archivo()` usando MD5 del contenido. Esto asegura que si se reprocesa el mismo archivo, el UUID generado sea idéntico, evitando duplicados lógicos en la base de datos de destino.

2. **Renombrado Inteligente (Prefijos)**:  
   Los archivos procesados ahora reciben un prefijo según su tipo:
   - `bs_` para Basal
   - `xp_` para XPAP
   - Archivos con múltiples procesamientos (ej. Basal + CPAP) recibirán ambos prefijos (ej. `bs_xp_archivo.rtf`).

3. **Estrategia de Archivado**:  
   Se elimina el archivo de la carpeta de entrada y se mueve automáticamente a:
   `procesados/YYYY-MM/`
   La fecha (Año-Mes) se extrae del contenido del informe (`fecha_estudio`). Si no se detecta, va a `procesados/sin_fecha/`.

---
# v3.1.1 -- Notas de refactoring - módulo principal y unificación

**Fecha:** 2025-11-09 21:40:36

## 1. Objetivo general
Reorganizar la lógica principal (`main.py`) para hacer el flujo más legible, escalable y robusto.  
Separar responsabilidades, mejorar el manejo de errores y permitir la extensión futura del pipeline.

---

## 2. Cambios estructurales principales

### 2.1 Nueva organización modular
Se crearon funciones específicas para cada responsabilidad:
- `parse_args()` → Manejo de argumentos CLI.
- `load_config()` → Carga y validación del archivo YAML.
- `setup_logging_from_config()` → Configura el logging según YAML o `--verbose`.
- `resolve_input_dir()` → Determina la ruta de entrada desde CLI o YAML y valida su existencia.
- `run_processing()` → Ejecuta el procesamiento de archivos y mide el tiempo.
- `report()` → Imprime y registra resultados del procesamiento.
- `maybe_unify()` → Llama a `analizar_y_unificar()` si existe una carpeta de salida definida.
- `orchestrate()` → Punto central que coordina todas las etapas y maneja excepciones.
- `main()` → Simple envoltorio con `sys.exit(orchestrate())`.

---

## 3. Cambios funcionales

### 3.1 Flujo principal
1. Cargar configuración YAML (`load_config`).
2. Configurar logging.
3. Validar ruta de entrada (`resolve_input_dir`).
4. Procesar directorio (`run_processing`).
5. Mostrar resumen (`report`).
6. Ejecutar análisis y reporte final (`maybe_unify`).

### 3.2 Manejo de errores
Se centralizaron excepciones con códigos de salida específicos:
- `EXIT_CFG` → error de configuración.
- `EXIT_INPUT` → error en la entrada.
- `EXIT_PROCESS` → error en el procesamiento.
- `EXIT_UNIFY` → error en la unificación.

### 3.3 Flags CLI nuevos
- `--no-process`: salta la fase de procesamiento.
- `--no-unify`: salta la fase de unificación.
- `--dry-run`: valida configuración sin ejecutar efectos.

---

## 4. Comportamiento actual de la unificación

`maybe_unify()` invoca `analizar_y_unificar(carpeta_csv)`, que:
- **No genera nuevos CSV.**
- Produce **un reporte Markdown** (`reporte_analisis_<timestamp>.md`) que resume diferencias de columnas entre CSV existentes.
- Agrupa por tipo de examen (basal, xpap, dam...) usando la función `_family_from_filename`.

### Estructura de salida actual
```
output/
├── basal.csv
├── xpap.csv
├── dam.csv
└── reporte_analisis_YYYY-MM-DD_HH-MM-SS.md
```

---

## 5. Beneficios logrados

- 🔹 Código más legible y modular.
- 🔹 Manejo de errores unificado y explícito.
- 🔹 Extensible: se pueden insertar fácilmente nuevas fases (p.ej. validación o carga a BigQuery).
- 🔹 Logging coherente y controlado.
- 🔹 CLI flexible para pruebas parciales y ejecución completa.

---

**Autor:** Refactoring automático asistido por ChatGPT  
**Proyecto:** `obsino-clisueno`  
**Versión:** Refactor main + análisis CSV (2025)

---
---

# v3.1.0 -- Notas de versión — 2025-11-08

## Cambios implementados

### 1. Salidas unificadas por tipo de examen
- Se eliminó la generación del archivo genérico `unificado.csv`.
- Ahora el sistema produce **un CSV unificado independiente por tipo de examen**, por ejemplo:
  - `unificado_basal.csv`
  - `unificado_xpap.csv`
- Cada archivo acumula los resultados procesados de ese tipo, manteniendo encabezados consistentes y sin duplicados.

### 2. Integración con el flujo principal
- El módulo `analizar_y_unificar()` dejó de ejecutarse como script independiente.
- Ahora se invoca **exclusivamente desde `main.py`** al final del procesamiento, después de generar los CSVs por tipo.
- Esto asegura un flujo ordenado y registro completo en el mismo log del proceso principal.

### 3. Reporte Markdown automático
- El análisis posterior (`analizar_y_unificar`) genera **siempre un reporte en formato Markdown**, sin crear CSVs adicionales.
- El nombre del reporte se genera automáticamente con timestamp, por ejemplo:
  `reporte_analisis_2025-11-08_14-32-11.md`
- Incluye:
  - Número y tipo de archivos analizados
  - Columnas faltantes o adicionales por grupo
  - Mapa de faltantes por columna (indica en qué archivos se producen)
  - Listado completo de columnas detectadas por archivo

### 4. Limpieza y coherencia del código
- Se eliminaron banderas y parámetros innecesarios (`escribir_salida`, `escribir_resumen_columnas_csv`, etc.).
- El código quedó reducido a una función clara y determinista:

```python
analizar_y_unificar(carpeta: str) -> str
```
  que devuelve únicamente la ruta del reporte generado.
  
- Los mensajes en consola y log se simplificaron:
  solo se muestra el resumen final (“Reporte generado” y “Análisis completado”).

### 5. Ajustes en `main.py`
- Se actualizó la llamada a:

```python
archivo_reporte = analizar_y_unificar(carpeta_csv)
logging.info(f"Reporte de análisis generado: {archivo_reporte}")
```
- Ya no se hace referencia a “unificado.csv”.


# v.3.0.3
Ajuste de basal/procesar_subir.py para coincidir con la nueva estructura de la tabla (incluyendo t90, t80 y t70)

# v.3.0.2
Ajuste de basal/procesar_basal.py para extraer valores de oximetria para calculo de t70, t80 y t90 

# v.3.0.1
Ajste del script de extracción para unificar archivos de resultados a la vez que analiza desde main.py

# v.3.0.0
Refactoring para aislar las funciones de cada examen, manteniendo el commons

## v3.3.1 - 2025-12-22

- Renombrado _version_control.md a CHANGELOG.md.
- Bump de versión de 3.3.0 a 3.3.1.
