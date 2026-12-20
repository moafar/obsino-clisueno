# E32 — Operación diaria desatendida PSG (v6.1.0)

**Decisiones del 20/12/2026:** disparador diario a las 03:00 de Colombia (incluidos fines de semana), mes anterior y mes actual; los meses más antiguos se revisan manualmente. Registro local de todas las invocaciones; correo de incidencias pendiente de una segunda fase. No se habilita producción con esta entrega.

## Componentes

- `scripts/run_psg_daily.py`: supervisor; usa el mismo bloqueo PSG que las CLI. Resuelve los dos meses en America/Bogota, ejecuta el anterior primero y delega todo procesamiento al orquestador E25/E26. Si el directorio de un periodo aún no existe, registra una advertencia, sin crearlo.
- `scripts/run_psg.py --execution-id`: identidad reservada para una ejecución nueva por el supervisor antes de invocar el proceso. Se conserva el comportamiento anterior cuando se omite; la reanudación sigue recibiendo el ID mediante `--resume`. El directorio existente nunca se reemplaza.
- `scripts/windows/register_psg_daily.ps1`: registra una tarea diaria **deshabilitada**, sin forzar ni sustituir una preexistente. Se configura Windows con StartWhenAvailable, IgnoreNew y sin reinicios ciegos ni límite temporal forzado; no depende de systemd.
- `logs/psg_daily/<id>.json`: una bitácora JSON atómica por invocación, excluida de Git. Contiene fecha Colombia, hora UTC de eventos, marcador versión y SHA Git si están disponibles, ID de lote, directorio mensual, recuentos, job_id, estados, reintentos y motivo codificado. El archivo `<id>.console.log` conserva la salida de la CLI; los logs internos de E25/E26 siguen siendo la evidencia detallada y deben mantenerse protegidos.

La bitácora diaria no registra nombres, documentos de identidad ni mensajes de error libres. Los logs existentes pueden contener rutas con nombres de pacientes; no enviarlos por correo ni versionarlos. No se elimina ningún artefacto (E24 sigue diferido).

## Recuperación y política de errores

El supervisor adquiere el bloqueo compartido antes de inspeccionar manifests o ejecutar lotes. Mantiene el descriptor heredado hasta terminar: incluso si un hijo sobrevive al supervisor, conserva la exclusión según E26. Si no obtiene el bloqueo, registra SKIPPED_LOCKED y no ejecuta nada.

Las ejecuciones automáticas se identifican por BATCH_STARTED persistido antes de invocar la CLI. Ante una nueva invocación bajo exclusión, se marca como INTERRUPTED la anterior que seguía RUNNING, se registra cualquier lote terminal cuyo padre no llegó a registrar el resultado y se reconcilian las ejecuciones propias pendientes antes de iniciar nuevos lotes, aunque correspondan a meses fuera de la ventana. No se reanuda automáticamente un lote manual incompleto. Una prevalidación manual inequívocamente fallida (ERROR, ninguna etapa ni artefacto) no impide operar; cualquier evidencia ambigua bloquea.

| Situación | Tratamiento |
|---|---|
| OK, WARNING, EMPTY | Estados normales. WARNING también cubre una carpeta mensual ausente. |
| Montaje temporalmente ausente o documentos recientes/cambiantes | Tres esperas de 5, 15 y 30 min; después BLOCKED. |
| Interrupción reconocible con evidencia (checkpoint si se inició extracción) | Reanudar el ID original; no generar un nuevo CSV para ese lote. |
| Journal de carga READY, SUBMITTED, PENDING, UNKNOWN, CONFIRMED, LOADED | Reanudar mediante E26; consultar el job original antes de cualquier reenvío. |
| Journal FAILED, carga sin journal, auditoría de extracción bloqueante, artefactos inconsistentes, error no clasificado | BLOCKED. No repetir automáticamente. |
| Lote automático sin manifiesto, lote manual pendiente o journal de carga huérfano | BLOCKED; revisión explícita. |
| Error no previsto | ERROR con tipo de error; consulta de registros detallados. |

Los reintentos de un lote mantienen un máximo de tres reanudaciones automáticas con esperas de 5/15/30 min, incluso entre invocaciones diarias; el inicio de cada reanudación queda persistido. Se requiere intervención para un fallo remoto confirmado porque el journal actual no distingue de forma suficiente entre error transitorio y permanente. Tampoco se modifica la protección que impide reintentar una carga interrumpida sin journal. Ningún fallo desencadena una extracción nueva de ese mismo lote.

El control de estabilidad comprueba .doc/.rtf con modificaciones de menos de 120 segundos; si detecta uno, aplaza el lote completo. Es un umbral conservador inicial, **no una garantía de que un productor no escriba después de comprobarlo**. Validar la ventana y el comportamiento real en DEV antes de PRD. No sustituir las protecciones de integridad del extractor.

## Instalación del disparador (PRD solo tras aprobación expresa)

Validar en Windows Server 2019 el nombre de la distribución (`wsl.exe --list` o, en la versión antigua de WSL de TERMINAL, `wslconfig.exe /l`), usuario Linux, cuenta Windows propietaria de la distribución y soporte de `-d`, `-u`, `--exec` en la versión instalada (`wsl.exe --help`). La hora local Windows debe corresponder a SA Pacific Standard Time; el registro se niega si no coincide. No cambiar la zona horaria automáticamente.

Desde PowerShell, con una copia local del script de registro, suministrar parámetros explícitos `Distribution`, `LinuxUser`, `WindowsUser`, `RepoRoot`, `InputRoot`, `ArchiveDest`, `Mount`, `TableId` y un TaskName exclusivo de DEV. Ejecutar desde una consola PowerShell nativa, no a través de un cuadro de credenciales abierto desde WSL. La contraseña de la cuenta Windows se solicita localmente mediante `Read-Host -AsSecureString`; no se comparte por chat ni Git. El PIN de Windows Hello no es la contraseña requerida por el registro con sesión cerrada. Comprobar que la cuenta dispone del permiso de inicio como tarea por lotes y puede iniciar WSL sin sesión abierta. Primero registrar deshabilitada y verificar acción, trigger y permisos. Usar datos sintéticos, rutas aisladas, staging del repositorio DEV y destino de prueba. Habilitar y ejecutar únicamente tras validación y autorización del responsable. Registrar la tarea productiva deshabilitada únicamente tras validar el instalador en un entorno aislado y obtener autorización específica.

Referencias del mecanismo:
- [New-ScheduledTaskSettingsSet](https://learn.microsoft.com/powershell/module/scheduledtasks/new-scheduledtasksettingsset).
- [Comandos WSL](https://learn.microsoft.com/windows/wsl/basic-commands).

## Seguimiento

Cada invocación devuelve código 0 para OK, WARNING, EMPTY y SKIPPED_LOCKED; 1 para ERROR o BLOCKED. Si Windows no logra iniciar WSL o crear la bitácora, se debe revisar el historial/resultado del Programador de tareas. No existe aún un observador externo para detectar servidor apagado o ejecución ausente: esa capacidad y el correo están pendientes y no deben darse por implantados.

Para un BLOCKED o ERROR, inspeccionar primero el JSON diario (reason, blocked_run_id y eventos); después el run.json del ID mencionado y los registros detallados. No eliminar manifiestos ni repetir la extracción para desbloquear. Resolver los lotes manuales desde el orquestador E26, previa revisión. El supervisor intentará continuar en la siguiente invocación si la evidencia lo permite.

## Evidencia inicial local (anterior a DEV)

- 20/20 pruebas sintéticas nuevas del supervisor: calendario, orden de meses, resultado vacío, inexistencia de mes, concurrencia, caída de montaje, documentos recientes, interrupción previa, reconciliación al finalizar, manifiesto/checkpoint ausente, journal manual, reintentos acumulados, prevalidación inerte y fallo de configuración.
- 3/3 pruebas existentes de psg_state: persistencia y bloqueo heredado incluso ante SIGKILL del padre, y evidencia de traslado.
- 2/2 pruebas específicas nuevas de identidad reservada: lote vacío simulado, rechazo de ID inválido y no reemplazo. Se ejecutaron con un stub exclusivo del import PyArrow (no se invocó Parquet); no equivalen a regresión funcional con dependencias reales.
- Verificación de sintaxis Python y ayuda CLI. PowerShell no disponible en este entorno; el script Windows se revisó documentalmente, no se ejecutó ni registró tarea.
- Al finalizar el desarrollo inicial quedaban pendientes la regresión completa y la prueba integrada DEV, además de las pruebas de operación desatendida, alertas y despliegue. Las evidencias DEV posteriores se registran a continuación; no se modificó PRD.

## Evidencias de DEV — 20/12/2026

- Rama `feature/psg-operacion-diaria-e32`, commit `1677ceecf29ef5022ba7682d7f8413a5a1af167a`. Se creó un worktree separado porque el DEV previo contenía cambios locales. Python 3.12.3 del entorno existente; `pip check` sin dependencias rotas. Regresión consolidada: 187/187 pruebas (86 extractor, 22 transformador, 36 cargador simulado, 43 scripts). La primera pasada de scripts encontró que `staging` no existía en el worktree limpio; se crearon `staging` y `logs` vacíos y se repitió solo esa suite (43/43 OK). No se tocó el entorno Python.
- DEV Windows zona `Romance Standard Time`, distribución Ubuntu WSL2, usuario Linux `rom`. Se verificó invocación de Python mediante `wsl.exe -d Ubuntu -u rom --exec` desde Windows.
- Copia aislada del código con proyecto ficticio `e32-test-inexistente.synthetic.psg_smoke_test`, credencial ficticia y dos carpetas mensuales vacías en NTFS/DrvFs. Ejecución manual el 20/12 a las 11:02:33 UTC: ambos lotes EMPTY, auditorías OK, cero filas y ningún job BigQuery. Se observó una irregularidad de pegado en Bash, pero los dos manifiestos de lote y la bitácora final confirmaron éxito.
- Prueba de disparador temporal en sesión **interactiva**: `OBSINO-PSG-E32-DEV-SMOKE`, fecha/hora local 12:19:05 (11:19:05 UTC), `LastTaskResult = 0`, `NumberOfMissedRuns = 0`, nueva bitácora EMPTY, dos lotes EMPTY, cero filas y ningún job BigQuery. Se retiró la tarea temporal, conservando evidencias. No se modificó la zona horaria. La prueba con modalidad Password no se completó porque el cuadro de credenciales perdía el foco y no se recordaba la contraseña DEV; el PIN no la sustituye. Se actualiza el instalador productivo para solicitud segura en consola nativa; la validación sintáctica posterior del script mediante `Parser.ParseInput` en PowerShell DEV fue satisfactoria (`Sintaxis PowerShell: OK`), sin registro de tarea. Queda pendiente su prueba real en WSL1.
- El responsable aprobó preparar MINOR v6.1.0, compatible con la versión anterior. Esta evidencia acredita regresión y disparo real en sesión abierta, **no** ejecución sin sesión, recuperación efectuada por disparador omitido, validación específica en WSL1 o envío de alertas. E32 no se cierra; producción conserva v6.0.2 hasta nueva autorización.

## Despliegue y validación en TERMINAL — 20/12/2026

**Alcance autorizado:** sincronizar v6.1.0, verificar el entorno y realizar una prueba desatendida aislada. Posteriormente se autorizó registrar la tarea productiva deshabilitada, sin procesar documentos de producción ni ejecutar cargas reales. Evidencia basada en las salidas comunicadas por el operador; no constituye una inspección remota independiente.

- Antes del despliegue: rama main en `8af452087acc40dab3446af165ea3949d37d03ad`, sin cambios versionados; se mantuvieron los directorios locales sin seguimiento. Bloqueo global disponible; seis manifiestos de ejecución, cinco journals de carga LOADED y una ejecución histórica ERROR del 29/11/2026 con ValueError, sin etapas, sin bloqueo de recuperación y sin artefactos. Cumple la condición de prevalidación inerte del nuevo supervisor; no se eliminó ni se modificó.
- Fast-forward protegido por el bloqueo PSG a `9ab77ec62b8679f51fddeab9a400ab20f9de3df5`, marcador v6.1.0, sin reinstalar dependencias ni conflictos. `pip check`: sin dependencias rotas. Suite `.venv/bin/python -m unittest discover -s scripts/tests`: 43/43 pruebas en 41,214 s. Los 187/187 casos de DEV siguen siendo evidencia complementaria, no una nueva regresión completa en PRD.
- Windows Server 2019: la versión antigua de `wsl.exe` no acepta `--list`. `wslconfig.exe /l` mostró Ubuntu-18.04 (predeterminada) y Ubuntu; solo Ubuntu permitió acceder al repositorio productivo como datosino y confirmar el SHA. Zona horaria: SA Pacific Standard Time (UTC-05:00, sin horario de verano). Cuenta Windows propietaria de WSL: TERMINAL\administrador. No se cambió la zona horaria ni compartió la contraseña.
- Prueba aislada: código exportado del commit desplegado mediante `git archive`; repositorio `/home/datosino/obsino/e32-smoke-Z7GSjo`, dependencia Python existente reutilizada mediante enlace a .venv, staging/logs propios; NTFS `/mnt/e/obsino-e32-smoke-piCvd2` con dos carpetas mensuales vacías y archivo separado. Configuración de copia modificada exclusivamente para utilizar `e32-test-inexistente.synthetic.psg_smoke_test` y credencial ficticia. Ejecución manual EMPTY a las 12:29:50 UTC según ID de bitácora, sin datos clínicos.
- Tarea temporal `OBSINO-PSG-E32-SMOKE-Z7GSjo`: instalador registrado satisfactoriamente con estado Disabled, acción WSL Ubuntu/datosino, LogonType Password, RunLevel Limited, StartWhenAvailable=True, IgnoreNew y disparador 03:00. Se cambió a disparador único de prueba (07:44:26 Colombia) tras autenticar de nuevo localmente con contraseña segura (el primer cambio sin contraseña devolvió 0x8007052e). El operador habilitó la tarea, cerró la sesión de Windows y volvió a conectarse tras el disparo.
- Resultado PowerShell: LastRunTime 20/12/2026 07:44:44 Colombia, LastTaskResult 0, NumberOfMissedRuns 0. Bitácora del supervisor: inicio 2026-12-20T12:44:27.266705+00:00, estado EMPTY, extracted=0. Lotes `20261220T124427_b62345a162c34ca093ad646b0a677135` y `20261220T124429_6126b97357c7485db113cce2c3409eb6`: ambos EMPTY, auditoría OK, extracted=0 y job_id=None. Los timestamps del Programador y de la bitácora se conservan tal como fueron comunicados; no se hizo una conciliación de sus diferencias de segundos. La tarea temporal fue eliminada con confirmación; se conservan ambos directorios y bitácoras como evidencia privada.
- Tarea definitiva `OBSINO-PSG-Diario` registrada con autorización y verificada **Disabled**: ejecuta `C:\Windows\System32\wsl.exe` con `-d Ubuntu -u datosino --exec /home/datosino/obsino/clisueno2/.venv/bin/python /home/datosino/obsino/clisueno2/scripts/run_psg_daily.py --input-root /mnt/e/RESULTADOS --archive-dest /mnt/e/RESULTADOS_OBSERVATORIO --mount /mnt/e --table-id tbl_psg_prd`. UserId Administrador, LogonType Password, RunLevel Limited, StartWhenAvailable=True, MultipleInstances IgnoreNew, StartBoundary 2026-12-20T03:00:00-05:00. No se habilitó ni ejecutó en producción.

**Estado de aceptación:** código v6.1.0 instalado en PRD y mecanismo de ejecución sin sesión interactiva validado con lotes vacíos. La prueba no acredita el arranque tras una ejecución omitida efectiva ni una recuperación real ante incidencias por el disparador; las pruebas sintéticas cubren ramas de recuperación y exclusión. El correo de alertas sigue diferido. Mantener E32 abierta (31/36) y la tarea definitiva deshabilitada hasta completar las validaciones y autorizar expresamente su activación. No se modificó BigQuery, el esquema, las credenciales productivas ni el flujo XPAP.

## Actualización posterior — 20/12/2026

El responsable confirmó el respaldo y verificación de las evidencias aisladas en `evidencias/e32-smoke-20261220.tar.gz`, la retirada de los temporales y la habilitación de `OBSINO-PSG-Diario`: Ready, primera ejecución el 21/12/2026 a las 03:00 de Colombia, aún no ejecutada al verificar. Se autorizó la operación y se mantiene E32 abierta por los criterios pendientes. La integración adicional de auditoría central PostgreSQL, cuya infraestructura está preparada y cuya versión v6.2.0, validada en DEV (208/208), WSL1 con transacción revertida y disparador Windows desatendido de conectividad, tiene promoción autorizada por [PR #16](https://github.com/moafar/obsino-clisueno/pull/16) y despliegue pendiente, se documenta en [E32 — auditoría PostgreSQL](e32_auditoria_postgres.md).
