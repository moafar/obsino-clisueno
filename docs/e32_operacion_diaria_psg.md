# E32 — Operación diaria desatendida PSG (desarrollo inicial)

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

## Instalación del disparador (solo DEV hasta aprobación expresa)

Validar en Windows Server 2019 el nombre de la distribución (`wsl.exe --list`), usuario Linux, cuenta Windows propietaria de la distribución y soporte de `-d`, `-u`, `--exec` en la versión instalada (`wsl.exe --help`). La hora local Windows debe corresponder a SA Pacific Standard Time; el registro se niega si no coincide. No cambiar la zona horaria automáticamente.

Desde PowerShell, con una copia local del script de registro, suministrar parámetros explícitos `Distribution`, `LinuxUser`, `WindowsUser`, `RepoRoot`, `InputRoot`, `ArchiveDest`, `Mount`, `TableId` y un TaskName exclusivo de DEV. La contraseña de la cuenta Windows se solicita localmente; no se comparte por chat ni Git. Comprobar que la cuenta dispone del permiso de inicio como tarea por lotes y puede iniciar WSL sin sesión abierta. Primero registrar deshabilitada y verificar acción, trigger y permisos. Usar datos sintéticos, rutas aisladas, staging del repositorio DEV y destino de prueba. Habilitar y ejecutar únicamente tras validación y autorización del responsable. No instalar una tarea productiva en esta fase.

Referencias del mecanismo:
- [New-ScheduledTaskSettingsSet](https://learn.microsoft.com/powershell/module/scheduledtasks/new-scheduledtasksettingsset).
- [Comandos WSL](https://learn.microsoft.com/windows/wsl/basic-commands).

## Seguimiento

Cada invocación devuelve código 0 para OK, WARNING, EMPTY y SKIPPED_LOCKED; 1 para ERROR o BLOCKED. Si Windows no logra iniciar WSL o crear la bitácora, se debe revisar el historial/resultado del Programador de tareas. No existe aún un observador externo para detectar servidor apagado o ejecución ausente: esa capacidad y el correo están pendientes y no deben darse por implantados.

Para un BLOCKED o ERROR, inspeccionar primero el JSON diario (reason, blocked_run_id y eventos); después el run.json del ID mencionado y los registros detallados. No eliminar manifiestos ni repetir la extracción para desbloquear. Resolver los lotes manuales desde el orquestador E26, previa revisión. El supervisor intentará continuar en la siguiente invocación si la evidencia lo permite.

## Evidencia local y pendientes

- 20/20 pruebas sintéticas nuevas del supervisor: calendario, orden de meses, resultado vacío, inexistencia de mes, concurrencia, caída de montaje, documentos recientes, interrupción previa, reconciliación al finalizar, manifiesto/checkpoint ausente, journal manual, reintentos acumulados, prevalidación inerte y fallo de configuración.
- 3/3 pruebas existentes de psg_state: persistencia y bloqueo heredado incluso ante SIGKILL del padre, y evidencia de traslado.
- 2/2 pruebas específicas nuevas de identidad reservada: lote vacío simulado, rechazo de ID inválido y no reemplazo. Se ejecutaron con un stub exclusivo del import PyArrow (no se invocó Parquet); no equivalen a regresión funcional con dependencias reales.
- Verificación de sintaxis Python y ayuda CLI. PowerShell no disponible en este entorno; el script Windows se revisó documentalmente, no se ejecutó ni registró tarea.
- Pendiente regresión completa sobre las dependencias fijadas (entorno local sin PyArrow y pandas 2.2.3), prueba integrada DEV con versiones de dependencias del proyecto, programación WSL real sin sesión interactiva, casos de ejecución omitida, recuperación, validación de disponibilidad y responsable, correo/monitor ausencias (diferidos), autorización y despliegue. E32 sigue abierta. No se incrementa automáticamente la versión ni se modifica PRD.
