# E32 — Disponibilidad de estudios PSG en Monitor Obsino

**Estado:** consulta, persistencia inicial y visualización implantadas el 20/12/2026 según evidencia del operador. Refresco automático desarrollado localmente, no publicado ni desplegado. E32 abierta; marcador vigente v6.2.0.

## Contrato de disponibilidad

- Origen: `observatorio-ino-1.clisueno.tbl_psg_prd` (BigQuery).
- Una fila por fecha de estudio de los 30 días completos anteriores al día actual en America/Bogota; COUNT(*) en la fuente, incluidos días con cero. El momento de la observación es CURRENT_TIMESTAMP() de la consulta BigQuery, no la hora de carga ni la fecha de estudio.
- Destino: `obsino.audit.psg_daily_availability` en mineriaino, con fecha_estudio DATE PRIMARY KEY, registros_disponibles BIGINT NOT NULL CHECK >= 0 y consultado_en TIMESTAMPTZ NOT NULL.
- PostgreSQL contiene recuentos agregados, no datos de pacientes. No utilizar `audit.load_control.rows_loaded` para PSG: registra inserciones confirmadas, no disponibilidad.
- Fotografía inicial: consulta 2026-12-20 17:50:23.846533 UTC, intervalo 20/11–19/12 inclusive, 30 filas, 335 estudios y seis días con cero. El operador confirmó COMMIT en mineriaino, permiso SELECT a metabase_reader y visualización real de los recuentos en Metabase. README_server.md y CHANGELOG_server.md actualizados por el operador. No se fabricaron cargas históricas.
- Metabase: Monitor Obsino, pestaña Carga diaria, pregunta Estado diario de ETL incluye PSG a partir del 21/12/2026, límite 04:00 Colombia provisional y estados 0 sin registro, 1 fallida, 2 pendiente, 3 exitosa, 4 advertencias, 5 omitida por bloqueo. La ausencia de registro no prueba que una ejecución no haya ocurrido.
- Pregunta Registros guardados últimos 30 días conserva los otros ocho pipelines; para PSG usa la fotografía con MAX(consultado_en) y fecha_estudio, mostrando NULL si no se consultó la fecha y 0 solo para cero confirmado. ETL es un filtro de texto de valor único.

## Refresco automático (candidato DEV)

`scripts/psg_availability.py` consulta BigQuery en modo lectura con la credencial declarada en el YAML, sin caché, dejando intactos documentos y tablas clínicas. La operación es opt-in: parámetro booleano adicional `"availability_enabled": true` dentro del archivo privado `.env.psg-audit.json`. Si falta o es false, se conserva exactamente la operación v6.2.0; no se consulta BigQuery. La tabla de disponibilidad solo corresponde al destino canónico productivo completo: un destino diferente o una invocación con tabla de prueba no puede actualizarla.

El supervisor diario la invoca después de replicar la auditoría y solo en finalizaciones OK, EMPTY o WARNING. ERROR, BLOCKED y SKIPPED_LOCKED conservan la fotografía anterior. Es una responsabilidad independiente de la carga: ni sus fallos ni su código de resultado cambian el JSON original, el estado ETL, el comprobante de audit.load_control o el código de salida del supervisor. Si la réplica de auditoría falla, todavía puede intentarse el refresco. No se modifica la acción ni el calendario de Windows.

Se usa el mismo helper de túnel estricto, passfile y exclusión local de auditoría; las operaciones se conectan por separado y de forma secuencial. Antes de abrir PostgreSQL se exige una fotografía de exactamente 30 fechas distintas consecutivas que correspondan a los días completos según la hora Colombia de la consulta, con marca temporal única con zona y recuentos enteros no negativos. UPSERT de las 30 filas en una transacción; no DELETE. Las filas previas se conservan fuera de la ventana y Metabase usa únicamente la marca temporal más reciente. Una fotografía anterior no reemplaza a otra posterior. Se verifica la igualdad de las 30 filas en PostgreSQL antes de confirmar. Una excepción SQL o discrepancia revierte la transacción; si se pierde la confirmación, el siguiente intento consulta de nuevo sin repetir el ETL. No se asegura el resultado si se pierde la conexión durante COMMIT; se puede conciliar consultado_en y recuentos en PostgreSQL.

Se conserva un intento JSON sin secretos ni datos clínicos en `logs/psg_daily/postgres_audit/availability/` (inicio, fin, id de invocación, estado, fecha de consulta, número de días y total cuando disponible; tipo de error controlado). Estados OK, PENDING, BUSY, STALE; una configuración desactivada o destino distinto no genera intentos. Un fallo de bitácora local tras commit requiere conciliación, no repetir la carga clínica. Reintento explícito de disponibilidad, **solo con autorización y configuración productiva habilitada**:

```bash
.venv/bin/python -m scripts.psg_availability
```

No dispara cargas ni reintenta audit.load_control; devuelve 0 solo en OK. La CLI existente de auditoría SQL sigue sin consultar BigQuery.

## Preparación productiva pendiente (no ejecutada)

Tras probar y publicar el candidato, conceder al rol dedicado ya existente permisos mínimos sobre la nueva tabla, sin ampliar sus derechos sobre audit.load_control:

```sql
GRANT SELECT, INSERT ON audit.psg_daily_availability TO obsino_psg_audit;
GRANT UPDATE (registros_disponibles, consultado_en)
    ON audit.psg_daily_availability TO obsino_psg_audit;
```

Verificar permisos reales y prueba aislada de PostgreSQL con ROLLBACK; no insertar datos de ensayo persistentes en PRD. Registrar cualquier cambio autorizado en README_server.md y CHANGELOG_server.md. Validar SQL real BigQuery con credencial autorizada de solo lectura y en ventana controlada. Mantener el parámetro desactivado hasta autorización explícita de despliegue. Una vez activado, comprobar 30 filas de la misma marca temporal, conciliación con BigQuery y gráfico Metabase; comprobar que una incidencia no repite las cargas y no reemplaza el último conjunto válido. No cerrar E32 hasta satisfacer sus otros criterios: operación diaria real, recuperación, ejecución omitida y alertas.

## Evidencia local — 20/12/2026

- Desarrollo aislado sobre archivos seleccionados de main `6fb8396f6e10ee3e78d8013d3e6d0e59dd129868` verificados por SHA de blob. No se creó commit, rama remota, etiqueta ni versión.
- 14/14 nuevas pruebas sintéticas: validación de ventana (zona Colombia), recuentos y marcas temporales, configuración compatible/deshabilitada, consulta de lectura simulada sin caché, UPSERT y conciliación transaccionales simulados, protección frente a fotografía anterior y reenvío, fallo de consulta/SQL, exclusión y aislamiento del resultado diario.
- Regresión afectada: 21/21 auditoría PostgreSQL, 20/20 supervisor diario, 3/3 bloqueo/estado; total 58/58. No se ejecutó el resto de la suite del orquestador ni la regresión de las capas porque no están disponibles todas sus dependencias (PyArrow, BigQuery y Psycopg). Los clientes se simularon deliberadamente; no hay evidencia de SQL real para el nuevo código en este entorno. Pendiente regresión completa en el worktree DEV real, prueba del módulo con conexiones controladas y autorización independiente de versión, promoción y despliegue.
