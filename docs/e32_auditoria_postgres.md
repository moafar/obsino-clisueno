# E32 — Auditoría centralizada de la operación PSG

**Estado:** MINOR v6.2.0 promovida a `main` mediante [PR #16](https://github.com/moafar/obsino-clisueno/pull/16), commit de fusión `83ce0fd73703fb2490cd7401c962e9433d540e78`, y desplegada el 20/12/2026 en TERMINAL/WSL1 con autorización. Implementación de referencia `5979172c017f05cd4d02e556e10341bc907f6789`, validada en DEV, WSL1 y prueba desatendida según evidencia posterior. Auditoría productiva configurada y conexión verificada; primera fila real pendiente. E32 permanece abierta.

## Infraestructura acreditada por el operador

- TERMINAL/Ubuntu WSL1: clave Ed25519 dedicada y archivo independiente de claves de servidor, con huellas verificadas. Túnel SSH no interactivo a mineriaino; localhost:15432 → localhost:5432. No se abrió PostgreSQL a la red.
- Cuenta SSH de sistema `obsino_psg_audit`, shell nologin y clave con `restrict,port-forwarding,permitopen="127.0.0.1:5432",command="/bin/false"`. La restricción por clave de forwarding TCP local no prohíbe todos los demás tipos de forwarding. La política específica de servidor `Match User` queda diferida con aprobación del responsable. No se modificaron sshd_config, firewall ni pg_hba.conf.
- Rol PostgreSQL `obsino_psg_audit` en `obsino`: CONNECT, USAGE del esquema audit, INSERT en `audit.load_control`, SELECT solo de load_id y source_file_hash. Sin SELECT general, UPDATE ni DELETE sobre esa tabla. Los grants no restringen INSERT por pipeline; no se modificaron políticas de filas, esquema o usuarios existentes.
- Psycopg 3.3.6 y psycopg-binary 3.3.6 instalados y comprobados en un entorno temporal independiente de producción. Conexión, inserción, duplicación idempotente y comprobación del hash verificadas; ROLLBACK de la transacción de ensayo. El operador confirmó actualización de README_server.md y CHANGELOG_server.md en mineriaino. No se copiaron credenciales ni documentos clínicos.

## Contrato y comportamiento

La fuente de verdad continúa siendo cada JSON diario finalizado en `logs/psg_daily/`. Se replica una fila por **invocación**, no por mes ni por ejecución manual del orquestador (`run_psg.py`). El destino real de datos clínicos sigue siendo BigQuery; PostgreSQL recibe solo metadatos sin datos clínicos.

| Columna PostgreSQL | Origen |
| --- | --- |
| load_id | Identificador de la bitácora diaria |
| pipeline_name / source_system | clisueno_psg_daily / PSG |
| target_schema / target_table | Dataset y tabla del destino explícitamente autorizado |
| source_file / source_file_hash | Ruta relativa del JSON local y SHA-256 de sus bytes exactos |
| source_start_date / source_end_date | NULL (no equivalen a fechas de estudios) |
| rows_read / rows_loaded | extracted / inserted confirmados por BATCH_FINISHED; cero si no consta confirmación |
| started_at / finished_at | Timestamps de la invocación; finalización NULL para INTERRUPTED (se desconoce el instante real) |
| status | OK/EMPTY → success; WARNING → warning; SKIPPED_LOCKED → skipped_locked; ERROR/BLOCKED/INTERRUPTED → failed |
| error_message | Estado y, cuando consta, código controlado o tipo de error; nunca mensajes libres ni excepciones completas |

Los recuentos solo representan etapas confirmadas localmente, incluso si un lote interrumpido pudo tener efectos todavía no conciliados. La siguiente invocación puede registrar la reconciliación (no se deben sumar recuentos de auditoría como pacientes únicos). En INTERRUPTED se suman únicamente BATCH_FINISHED ya registrados. STARTING/RUNNING no se replican; el supervisor existente identifica RUNNING interrumpidos bajo su bloqueo. Las bitácoras STARTING que no llegaron a confirmar un estado terminal requieren revisión; no se inventa una finalización. Los errores previos a resolver el YAML se atribuyen al destino configurado solo si consta la tabla solicitada explícitamente.

### Garantías de envío

- Después de finalizar el supervisor se intenta enviar registros de ese destino, incluidos los pendientes anteriores. Sin configuración local no se establece conexión ni se cambia la operación.
- El túnel usa OpenSSH con verificación estricta Ed25519, clave dedicada, modo no interactivo, reenvío de loopback, proceso en primer plano y socket UNIX de control temporal; se termina el proceso al finalizar normalmente o ante excepción manejada. El bloqueo de auditoría es independiente del bloqueo de extracción/carga. Si el puerto local está ocupado o el túnel no puede establecerse, los registros quedan pendientes.
- INSERT parametrizado, `ON CONFLICT (load_id) DO NOTHING`, verificación del hash dentro de una transacción por fila. Solo se guarda un comprobante local después de confirmar la transacción. Reiniciar tras un commit incierto o pérdida de comprobante reintenta la misma identidad. Un hash diferente no se sobrescribe ni se resuelve automáticamente.
- Registros locales de auditoría PostgreSQL, excluidos de Git: `logs/psg_daily/postgres_audit/receipts/<id>.json` (identificador, hash y momento de confirmación), y `logs/psg_daily/postgres_audit/attempts/*.json` (cada intento, recuentos y tipos de errores no confidenciales). No se modifican las bitácoras originales, ni se necesita repetir la extracción/carga para reintentar la auditoría.
- Fallo de conexión, permisos, integridad o persistencia del comprobante: intento PENDING, salvo concurrencia BUSY; la siguiente invocación reintenta sin cambiar el estado ni el código de salida del ETL. Los errores se registran sin cadenas de conexión ni credenciales. Si falla la propia escritura local, se informa por stderr y los JSON originales permanecen como fuente de reintento. Una terminación abrupta del proceso puede dejar el túnel vivo; ante puerto ocupado persistente revisar el proceso SSH y el estado de las bitácoras, no matar conexiones ajenas.

## Activación explícita (solo cuando se autorice y valide el despliegue)

1. En el entorno virtual que ejecutará el supervisor, instalar exclusivamente el nuevo controlador con las versiones fijadas:

   ```bash
   python -m pip install -c constraints.txt 'psycopg[binary]==3.3.6'
   python -m pip check
   ```

2. Crear fuera del repositorio, en el sistema de archivos Linux, un archivo libpq passfile privado de propietario exclusivo (modo 0600). Introducir mínimamente estos campos separados por dos puntos: `127.0.0.1:15432:obsino:obsino_psg_audit:CONTRASEÑA`. Escapar los dos puntos y barras invertidas del secreto tal como requiere el formato pgpass. No guardar la contraseña en Git, argumentos, historial de consola, variables PGPASSWORD ni JSON de configuración. Verificar permisos y probar con credencial real sin imprimirla.

3. Crear `.env.psg-audit.json` en la raíz del repositorio productivo (excluida por .gitignore). Ejemplo **sin credenciales**; reemplazar IP de documentación por la dirección interna verificada y las rutas por las locales reales:

   ```json
   {
     "destination": "observatorio-ino-1.clisueno.tbl_psg_prd",
     "ssh_host": "192.0.2.10",
     "ssh_user": "obsino_psg_audit",
     "ssh_key": "~/.ssh/obsino_psg_audit",
     "known_hosts": "~/.ssh/obsino_psg_audit_known_hosts",
     "pg_database": "obsino",
     "pg_user": "obsino_psg_audit",
     "pg_passfile": "~/.config/obsino/psg-audit.pgpass"
   }
   ```

No se requiere modificar la acción de la tarea Windows: el supervisor carga la configuración local si existe y coincide la tabla solicitada; cada journal debe coincidir en su destino completo, salvo el caso explícito de error previo a configuración descrito arriba. No copiar este archivo a entornos de prueba. La configuración puede retirarse para deshabilitar la réplica sin borrar journals ni comprobantes.

Reintento manual exclusivo de auditoría, sin invocar ETL y desde la raíz con el entorno virtual correspondiente activo:

```bash
.venv/bin/python -m scripts.psg_postgres_audit
```

El comando termina en 0 si la réplica no tiene errores y en 1 si está deshabilitada, ocupada o pendiente. Revisar `attempts/` y `receipts/` ante incidencias. No borrar comprobantes para forzar actualizaciones; la reconciliación ante conflicto debe ser expresa. La comprobación automática de ejecución ausente y la adaptación del dashboard (incluidos warning y skipped_locked) quedan pendientes; un fallo de PostgreSQL no constituye un fallo del ETL.

## Evidencia de desarrollo local

- 21/21 pruebas sintéticas nuevas: estados, recuentos, errores sin datos sensibles, destino, identidad, hash, comprobantes, caída de conexión, commit incierto, duplicación, concurrencia, permisos de archivo de contraseña y parámetros de SSH; SQL y túnel simulados.
- Regresión: 20/20 supervisor diario, 3/3 primitivas de persistencia y bloqueo; 44 pruebas en total. Compilación sintáctica de scripts y comprobación de exclusión en Git del archivo de configuración y comprobantes. Pruebas ejecutadas sobre archivos seleccionados del commit base verificados por hash en un entorno Linux/Python 3.12.16, sin PyArrow ni acceso a PostgreSQL/WSL1 reales. No se ejecutó la suite completa del repositorio (187 pruebas previas) ni se instalaron dependencias en PRD.
- En esa validación inicial quedaban pendientes la regresión completa DEV, el nuevo lanzador WSL1 y la ejecución sin sesión interactiva. Autorizar por separado versión, promoción y despliegue.

## Validación posterior y preparación v6.2.0 — 20/12/2026

Evidencias comunicadas por el operador sobre el commit de implementación `5979172c017f05cd4d02e556e10341bc907f6789`:

- Worktree DEV independiente y entorno Python aislado con dependencias de las tres capas y Psycopg 3.3.6 bajo constraints; `pip check`: No broken requirements found.
- Regresión integral desde la raíz del repositorio: extracción 86/86 en 5,848 s; transformación 22/22 en 31,263 s; carga 36/36 en 19,711 s; scripts 64/64 en 15,000 s. Total **208/208**. Los avisos de UUID repetidos en pruebas sintéticas de transformación fueron esperados; todas las suites finalizaron OK.
- En TERMINAL WSL1 se clonó la rama en directorio temporal independiente, commit comprobado, con entorno aislado Psycopg 3.3.6. El módulo real `row_from_journal`, `connect` y `send_row` se probó usando un JSON sintético EMPTY y un passfile temporal modo 0600, con túnel SSH de control automatizado. Dos envíos idempotentes dentro de una transacción externa `force_rollback=True`; consulta posterior confirmó inexistencia del ID de ensayo. Se cerró túnel y retiró credencial temporal al terminar. Sin cambios en `clisueno2`, esquema, BigQuery ni tarea Windows productiva.
- Esta prueba acredita el socket de control OpenSSH y la autenticación PostgreSQL mediante passfile en WSL1, no la ejecución programada sin sesión Windows del nuevo módulo ni la persistencia de una auditoría productiva. E32 continúa abierta (31/36). La política SSH específica permanece diferida por decisión del responsable.
- El responsable aprobó la preparación MINOR v6.2.0 por incorporación funcional compatible. Pendiente prueba del nuevo módulo sin sesión interactiva, autorización de promoción y despliegue, configuración local productiva y verificación de la primera ejecución real. No se repitieron pruebas tras cambios exclusivamente documentales y de marcador.

## Validación desatendida y promoción autorizada — 20/12/2026

- En el entorno aislado WSL1 `psg-audit-smoke-sUhlbm`, se preparó un passfile temporal modo 0600 y un script de ensayo que usa `audit.connect(config)` para una consulta de solo lectura `SELECT current_user, current_database()` y registra un JSON de estado. Código funcional idéntico al candidato v6.2.0; este último solo cambia documentación y marcador. No se utilizó el supervisor productivo ni se insertaron filas.
- El operador registró la tarea Windows temporal `OBSINO-PSG-AUDIT-SMOKE` para una sola ejecución a los cinco minutos, con la cuenta Windows propietaria de Ubuntu WSL1, usuario Linux datosino y LogonType Password. Cerró sesión y volvió a entrar después del disparo.
- Programador: LastRunTime 20/12/2026 11:58:58 Colombia, LastTaskResult 0, NumberOfMissedRuns 0. JSON creado por el módulo: started_at `2026-12-20T16:58:59.827882+00:00`, state `OK`, finished_at `2026-12-20T16:59:01.302339+00:00` (1,474457 s). Confirma túnel y autenticación en PostgreSQL sin sesión Windows iniciada según evidencia comunicada por el operador; no confirma auditoría integral de una ejecución clínica real.
- El operador confirmó retirada de tarea temporal, copia verificada del JSON a `evidencias/psg-audit-smoke-20261220.json` y eliminación del directorio temporal, incluida la credencial. Sin modificar código, entorno Python ni tarea productiva.
- Promoción v6.2.0 a main autorizada por el responsable mediante [PR #16](https://github.com/moafar/obsino-clisueno/pull/16). No se repite la regresión por estas actualizaciones exclusivamente documentales. Antes de desplegar: autorización independiente, verificación SHA, instalación de dependencias de auditoría con constraints, configuración y passfile local, y comprobación de primera ejecución productiva y su registro central. No cerrar E32.

## Despliegue y activación productivos — 20/12/2026

Evidencias comunicadas por el operador (sin inspección directa del servidor ni de PostgreSQL en esta revisión):

- Autorización independiente de despliegue y activación. Bloqueo global disponible; fast-forward protegido de `9ab77ec62b8679f51fddeab9a400ab20f9de3df5` a `83ce0fd73703fb2490cd7401c962e9433d540e78` en `~/obsino/clisueno2`, marcador v6.2.0. Instalación de Psycopg y psycopg-binary 3.3.6 bajo constraints en el entorno virtual existente; `pip check` sin dependencias rotas.
- Regresión específica PRD: 64/64 pruebas de scripts, 33,211 s. No se repitieron las otras suites DEV (208/208 en conjunto), ni se procesaron documentos clínicos durante el despliegue.
- Passfile productivo creado fuera del repositorio con permisos 0600. Configuración opt-in `.env.psg-audit.json` ignorada por Git y activada después de verificar autenticación mediante el módulo real. No se versionaron credenciales.
- La ejecución independiente `.venv/bin/python -m scripts.psg_postgres_audit` devolvió `PSG AUDIT OK: SQL=0; errores=0`. No se acredita persistencia de una invocación real: no había bitácoras productivas finalizadas pendientes de réplica.
- Programador `OBSINO-PSG-Diario`: próxima ejecución 21/12/2026 03:00 Colombia; LastRunTime 30/11/1999 00:00 y LastTaskResult 267011 (todavía no ejecutada). Sin cambio de horario ni de tarea.

Criterio pendiente de validación: conciliar el resultado de la primera ejecución programada con el JSON diario finalizado, su comprobante de envío y exactamente una fila de `clisueno_psg_daily` en `obsino.audit.load_control`, comparando ID, hash, estado, tiempos y recuentos según el contrato. No forzar una nueva carga para obtener evidencia. E32 continúa abierta (31/36); pendientes de monitor, disparos omitidos, recuperación operativa, alertas y política SSH específica diferida.

## Actualización del monitor — 20/12/2026

El operador confirmó la adaptación de Metabase al semáforo PSG con estados 0–5 y el gráfico de disponibilidad de los últimos 30 días, separado de `audit.load_control`. Se creó e inicializó `audit.psg_daily_availability` en mineriaino; 30 días y 335 estudios. El refresco automático independiente fue promovido, desplegado y activado en v6.3.0 mediante [PR #17](https://github.com/moafar/obsino-clisueno/pull/17); primera fotografía manual real conciliada en PostgreSQL (30 días, 335 estudios y seis ceros, 2026-12-20 14:48:05.972715-05 (19:48:05.972715 UTC)). No equivale a una ejecución ETL ni a una fila de audit.load_control. Véase [disponibilidad PSG](e32_disponibilidad_psg.md). La validación de la primera ejecución productiva y la recuperación siguen pendientes.
