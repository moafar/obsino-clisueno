# E32 — Auditoría centralizada de la operación PSG

**Estado:** desarrollo autorizado el 20/12/2026 en `feature/psg-audit-postgres`, desde `8f52693b7439c60534dec7e9d9f74878e77e3559` (main v6.1.0). Sin promoción ni despliegue. E32 permanece abierta.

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
- Antes de promoción: validar suite completa en DEV con dependencias fijadas; validar el nuevo socket de control SSH y passfile en WSL1, comprobar envío idempotente en transacción revertida y confirmar comportamiento sin sesiones interactivas. El ensayo de infraestructura con el túnel SSH manual no equivale a una validación del nuevo lanzador. Autorizar por separado versión, promoción y despliegue.
