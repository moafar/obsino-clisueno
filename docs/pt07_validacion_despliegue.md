# PT07 — Validación, integración y preparación del despliegue PSG

**Versión productiva:** v6.0.1, commit `7351172f5795a4768e4b2c8e465ec50784ac22a6`, publicado en `main` e instalado en PRD mediante fast-forward. El marcador visual `v6.0.1` coincide con la cabecera de `CHANGELOG.md`.

**Seguimiento vigente:** E27, E28 y E30 completadas. El responsable aceptó formalmente el cierre de E30 el 29/11/2026. La siguiente acción de PT07 es resolver formalmente la PR #12 (E29). Progreso global 30/36 (83,33 %) y PT07 3/4 (75 %).

**Antecedentes:** la revisión local de PT07 se realizó el 28/11/2026 sobre `5d5388c65a9faf1f5d73b50dcb06517b4bb634c4` más los cambios de PT07. La validación operativa posterior y el cierre de E28 están en [el informe de resultados](e28_resultados_validacion.md). La sección 7 conserva el procedimiento de despliegue y registra el seguimiento posterior.

## 1. Revisión integral y contratos

| Frontera / control | Resultado de revisión |
|---|---|
| Documentos → extracción/auditoría | DOC y RTF; identificación basal, rechazo individual normalizado y contabilizado una vez. Inventario, archivado y conciliación bloqueantes; calidad clínica numérica tolerada es advertencia. Auditoría integrada, sin MD5 de archivados o duplicados. |
| CSV crudo → transformación | 159 campos en nombre y orden del YAML; lectura como texto. UUID canónico y metadatos técnicos bloqueantes, incluso en filas descartadas. E19 conserva primera aparición en el orden de filas y, cuando se seleccionan varios CSV, orden lexicográfico de nombres. |
| Transformación → Parquet | 158 campos: 13 STRING, 31 INT, 113 FLOAT y 1 DATE lógico. PyArrow/Snappy, `string`, `Int64`, `Float64`, `datetime64[ns]`; Arrow `string`, `int64`, `double`, `timestamp[ns]`. Validación exacta antes de publicar sin reemplazo. |
| Parquet → BigQuery | Nombres, orden y tipos físicos estrictos. `load_table_from_dataframe()` con esquema YAML; DATE se convierte explícitamente mediante el esquema del cliente. UUID, ceros iniciales, NULL y JSON se conservan. Esquema físico esperado: 158 columnas NULLABLE, sin particionamiento por columna ni clustering (E21, evidencia declarada por el responsable; no consultada ahora). |
| Completitud | 124 indicadores lógicos DOC / 129 RTF, edad como un indicador. Cero presente. La medida sigue siendo de presencia extraída, no de validez clínica tras transformar. No hay umbral mínimo; el indicador técnico debe estar presente, ser finito y estar en 0–100. |
| Incidencias | Solo el transformador genera `meta_incidencias_calidad`; el auditor clasifica según campo sin modificar datos ni depender de ese JSON. Ausencia admitida de ID/fecha y conversiones toleradas siguen E16–E20. No se inventan identificadores ni fechas. |
| Idempotencia/carga | E23: UUID existentes omitidos, WRITE_APPEND, recibidos = omitidos + enviados, enviados = output_rows = insertados; sin trabajo cuando enviados = 0. E26 persiste identidad/plan antes de enviar y consulta trabajos inciertos. |
| Concurrencia/recuperación | Bloqueo global compartido por seis CLI, heredado por hijos, más bloqueos de archivado/tabla. READY reserva el destino y reconsulta UUID; prioridad determinista entre READY heredados. SUBMITTED/PENDING/UNKNOWN no se reenvían. Etapas confirmadas se verifican y omiten; inconsistencia deja `recovery_blocked`. |
| Persistencia | JSON por reemplazo sincronizado; Parquet por temporal validado/enlace sin reemplazo; journal documental previo al movimiento; cierre postcarga por enlace/retirada. Los artefactos y estados necesarios permanecen. |
| XPAP | Conserva XLSX, reglas y carga actuales; se incluyen regresiones de lectura, transformación y carga. Las modificaciones históricas de imports por separación de paquetes se distinguen de cambios de lógica. |

Se reutilizaron E05, E06–E07, E23, E34–E36 y E25–E26. No se repitieron benchmarks. Las garantías demostradas son locales y con BigQuery simulado; no equivalen a una validación operativa real.

## 2. Pruebas y entorno observado

Entorno DEV observado: Python 3.12.3, pandas 2.3.3, PyArrow 23.0.1, google-cloud-bigquery 3.40.1, openpyxl 3.1.5, striprtf 0.0.29 y PyYAML 6.0.3. `catdoc` disponible en `/usr/bin/catdoc`. `pip check`: **No broken requirements found**. No se instalaron dependencias. Los requirements se mantienen por capa. La instalación candidata de E30 usa adicionalmente las 72 restricciones verificadas en WSL1 (sección 7).

Se ejecuta una sola batería con cuatro procesos, evitando colisiones entre módulos de prueba homónimos de extracción y carga:

```bash
PYTHONPATH=1_extract .venv/bin/python -m unittest discover -s 1_extract/tests
PYTHONPATH=1_extract:2_transform .venv/bin/python -m unittest discover -s 2_transform/tests
PYTHONPATH=1_extract:2_transform .venv/bin/python -m unittest discover -s 3_load/tests
.venv/bin/python -m unittest discover -s scripts/tests
```

| Suite | Casos | Resultado | Tiempo informado por unittest |
|---|---:|---|---:|
| Extracción / auditoría / archivado | 78 | OK | 4,825 s |
| Transformación, incluida XPAP | 21 | OK | 23,033 s |
| Carga / recuperación, incluida XPAP | 36 | OK | 17,370 s |
| Scripts / CLI / integración / concurrencia | 21 | OK | 13,279 s |
| **Total** | **156** | **Todos satisfactorios** | Procesos concurrentes; no sumar como duración total |

Batería ejecutada una sola vez, después de las correcciones descritas; no fue necesario repetir pruebas. `git diff --check` pasa en los archivos de PT07. Los procedimientos se comprobaron además con `bash -n` y `ast.parse`, sin ejecutarlos. La incidencia de espacios preexistente en `docs/refactoring-proposal.md` permanece ajena al alcance.

La cobertura incluye el caso PT07 con RTF sintético, CLI reales de extracción/transformación, Parquet y recuperación de una carga confirmada cuya respuesta se pierde; el montaje y BigQuery se simulan. Comprende también contratos/diccionario, rechazos, lotes vacíos, incidencias, completitud por formato/sección, UUID, primera aparición, Parquet exacto, colisiones, fallos de escritura, consulta parametrizada, primera carga, repetición total/parcial, JSON/NULL, carga confirmada seguida de fallo local, resultado remoto pendiente/desconocido, READY obsoleto, estados inválidos, SIGKILL, bloqueo heredado y bloqueo persistente de reanudación. Incluye integración sintética CSV → transformación → Parquet → carga simulada y CLI real de extracción/auditoría sobre un lote vacío. No prueba conversión de una colección real DOC/RTF ni el servicio remoto.

## 3. Defectos demostrados y correcciones

1. **Carga aceptaba UUID malformados.** Reproducción local previa: `validate_psg_uuids()` devolvía `['not-a-uuid']`. Se exige el mismo formato canónico `[0-9a-f]{32}` que en transformación, sin corregir silenciosamente el valor. Fixtures PSG actualizados a UUID sintéticos válidos; XPAP conserva sus identificadores.
2. **Carga aceptaba completitud NULL.** Reproducción previa: `validate_psg_values()` retornaba normalmente con una serie Float64 nula. E05 lo considera bloqueante técnico. Se rechaza antes de deduplicar o cargar; 0 % continúa siendo válido e informativo. La nulabilidad física de BigQuery no sustituye estas reglas del ETL.
3. **El fallback T90 imponía coherencia matemática clínica.** Un caso sintético con 11 minutos y TST 10 se rechazaba con `No se puede derivar oxi_t90_pct…`. Se eliminan las comparaciones de signo/rango entre variables clínicas. Se conserva la fórmula, los valores reportados y los operandos; denominador cero deja el derivado NULL. La prueba que exigía rechazo por relación clínica se sustituye por comprobaciones explícitas de preservación y ausencia de esa barrera, conforme a E05.
4. **Instrucciones operativas obsoletas.** README raíz/de capas/de declaraciones todavía mencionaban rutas de config retiradas, PSG XLSX, colisiones con sufijo temporal y una batería pytest conjunta que colisiona por módulos homónimos. Se corrigen a contrato compartido, PSG Parquet, journal determinista y procesos de pruebas separados. En esa revisión se conservó el marcador v5.0.1.

Archivos funcionales: `3_load/main.py` y `2_transform/psg/core/transforms.py`; regresiones en sus suites y fixtures PSG, e integración nueva `scripts/tests/test_pt07_pipeline.py`. Documentación: README raíz/de capas/de declaraciones, TODO y este único informe consolidado. Cambios funcionales limitados a esos dos controles del cargador y al fallback T90. No se añaden reglas clínicas, columnas, dependencias ni mecanismos de compatibilidad.

## 4. Riesgos y decisiones pendientes

- **Rutas de operación:** ajuste previo a E28 aplicado: PSG no tiene rutas documentales en YAML. Cada ejecución nueva exige `--input`/`--archive-dest`; deben ser disjuntos y cumplir acceso/dispositivo/montaje. En test se declara cada raíz protegida mediante `--protected-root` repetible y obligatorio. El responsable selecciona las rutas autorizadas; no hay defaults de producción ni traslado automático para adaptarlas.
- **PR12 sigue abierta:** cierre formal pendiente; no volver a fusionar su rama. Véase sección 6.
- **Alcance de E28:** la validación se cerró sobre la muestra ensayada. Las diferencias con los 9.080 UUID/9.083 filas históricos siguen sin conciliarse contra una población equivalente. Esa referencia no es una expectativa universal: hay tres filas adicionales de procedencia no verificada y las poblaciones pueden ser distintas.
- E04 tomó WSL2 y ext4 para los intermedios como referencia. PRD usa WSL1 con LXFS para el estado y DrvFs para los documentos NTFS. La validación funcional aislada de E30 está documentada en la sección 7 y la aprobación formal para v6.0.0 quedó registrada el 29/11/2026. El preflight comprueba montaje real/acceso, pero no certifica por sí solo que el volumen Windows sea NTFS ni su disponibilidad futura.
- No hay unicidad global frente a escritores externos ni transacción entre BigQuery y disco. Pérdida eléctrica, reinicio WSL, caída del kernel y restauración de copias con inode distinto no están demostrados. Las pruebas E26 de fallo y SIGKILL son de software local.
- Una extracción sin checkpoint final no puede tratarse como inventario completo: se recuperan movimientos demostrados y se detiene para revisión. Estados anteriores a E26 pueden carecer de huellas/identidad suficientes; no hay migración automática. `recovery_blocked` no se levanta repitiendo el comando.
- E24 permanece aplazada: el historial CSV es necesario para UUID y archivados fallidos. Su volumen y los journals crecen; no se aplica limpieza ni SQLite.
- Faltan volumen diario, ventana operativa y disponibilidad/tiempo máximo aprobados. Usar los tiempos observados en E28 como evidencia y acordar estos parámetros antes de la programación E32. Este PT07 no instala programación.
- Se preservan cambios locales ajenos: un espacio final en `docs/refactoring-proposal.md`, `TODO.md:Zone.Identifier` y `logs/` sin seguimiento. No incluirlos en la entrega ni inspeccionar sus posibles datos clínicos.

## 5. E28 — Protocolo operativo de referencia

Esta sección conserva el protocolo preparado antes del ensayo. La ejecución efectiva, las variaciones respecto al plan y el cierre formal constan en [los resultados de E28](e28_resultados_validacion.md).

Para instalaciones nuevas del candidato se aplica la receta con `constraints.txt` de E30. Los comandos de esta sección conservan el contexto histórico de E28.

### 5.1 Autorización, aislamiento y parámetros

Responsable: designar ejecutor y revisor. Requiere autorización separada para documentos reales y BigQuery **de prueba**. El proveedor entrega una copia de referencia inmutable de documentos 2024 y, si existe, una referencia local de UUID históricos. Nunca usar un origen de PRD como entrada del pipeline. Exigir muestra con DOC y RTF cuando ambos estén disponibles; documentar ausencias de formato.

Los siguientes parámetros son obligatorios y deben registrarse en evidencia restringida; no son valores existentes ni aprobados por este informe. `PSG_CANDIDATE_SHA` será el commit revisado que incluya PT07, una vez se autorice su creación. No usar únicamente `5d5388c`, que no contiene estas correcciones.

```bash
set -euo pipefail
unset PYTHONOPTIMIZE PSG_EXTRA_RUN_JSONS PSG_CHECK_SUFFIXES
export PSG_REVIEW_REPO=/home/rom/obsino/clisueno
: "${PSG_CANDIDATE_SHA:?SHA candidato autorizado}"
: "${PSG_REFERENCE_2024:?copia de referencia autorizada e inmutable}"
: "${PSG_DOC_MOUNT:?montaje NTFS de laboratorio, distinto de /}"
: "${PSG_COPY_ROOT:?directorio NUEVO de copias bajo ese montaje}"
: "${PSG_PROTECTED_ROOTS:?raíces protegidas declaradas por el responsable, separadas por :}"
: "${PSG_TEST_PROJECT:?proyecto de prueba distinto de observatorio-ino-1}"
: "${PSG_TEST_DATASET:?dataset independiente con prefijo pt07_}"
: "${PSG_TEST_TABLE:?tabla nueva con prefijo pt07_psg_}"
: "${PSG_BQ_LOCATION:?región aprobada para el dataset de prueba}"
: "${PSG_TEST_KEY:?JSON de cuenta exclusiva de pruebas, sin acceso a PRD}"
export PSG_EVAL_ROOT="$(mktemp -d "$HOME/pt07-psg.XXXXXXXX")"
export PSG_CODE="$PSG_EVAL_ROOT/code"
export PSG_EVIDENCE="$PSG_EVAL_ROOT/evidence"
umask 077
mkdir "$PSG_CODE" "$PSG_EVIDENCE"
git -C "$PSG_REVIEW_REPO" archive --format=tar "$PSG_CANDIDATE_SHA" > "$PSG_EVAL_ROOT/code.tar"
tar -xf "$PSG_EVAL_ROOT/code.tar" -C "$PSG_CODE"
printf '%s\n' "$PSG_CANDIDATE_SHA" > "$PSG_EVIDENCE/candidate.sha"
python3 -m venv "$PSG_CODE/.venv"
"$PSG_REVIEW_REPO/.venv/bin/python" -m pip freeze > "$PSG_EVIDENCE/requirements-dev.txt"
# Revisar que el snapshot no contenga rutas locales no portables ni URLs con secretos.
"$PSG_CODE/.venv/bin/python" -m pip install -r "$PSG_EVIDENCE/requirements-dev.txt"
"$PSG_CODE/.venv/bin/python" -m pip check
cd "$PSG_CODE"
mkdir staging logs
```

El responsable debe verificar también los permisos/ACL de las copias NTFS y el acceso restringido a logs/estados. La cuenta necesita crear trabajos en el proyecto de prueba y leer/escribir únicamente el dataset de prueba; nunca reutilizar la clave productiva. Verificar esas restricciones con el administrador. Confirmar WSL2 (`uname -r`), montaje (`mountpoint "$PSG_DOC_MOUNT"`, `findmnt -T "$PSG_DOC_MOUNT"`) y ext4 nativo (`findmnt -T "$PSG_CODE/staging"`). Confirmar NTFS en Windows: DrvFs puede presentarse como 9p. Si el snapshot de dependencias no se reproduce, detenerse y volver a validar ese entorno antes de usar documentos.

Configurar **solo el destino BigQuery en el YAML del código aislado**, preservando el YAML DEV/PRD. Las rutas documentales se pasan por CLI, no se escriben en el YAML. `PSG_PROTECTED_ROOTS` es un parámetro del protocolo de preparación de copias; el extractor no lee esa variable: en modo test recibe cada ruta mediante `--protected-root`.

```bash
.venv/bin/python - <<'PY'
import os,re
from pathlib import Path
import yaml
p=Path('0_declarations/psg.yaml'); c=yaml.safe_load(p.read_text())
e=os.environ; mount=Path(e['PSG_DOC_MOUNT']).resolve(); root=Path(e['PSG_COPY_ROOT']).resolve()
reference=Path(e['PSG_REFERENCE_2024']).resolve()
assert mount != Path('/') and mount.is_mount() and root != mount and root.is_relative_to(mount)
assert not root.exists() and reference.is_dir()
protected=[Path(x).resolve() for x in e['PSG_PROTECTED_ROOTS'].split(os.pathsep) if x]
assert protected
assert not any(root.is_relative_to(x) or x.is_relative_to(root) for x in protected)
assert not (root.is_relative_to(reference) or reference.is_relative_to(root))
assert e['PSG_TEST_PROJECT'] != c['load']['project_id']
assert re.fullmatch(r'[a-z][a-z0-9-]+', e['PSG_TEST_PROJECT'])
assert re.fullmatch(r'pt07_[A-Za-z0-9_]+',e['PSG_TEST_DATASET'])
assert re.fullmatch(r'pt07_psg_[A-Za-z0-9_]+',e['PSG_TEST_TABLE'])
key=Path(e['PSG_TEST_KEY']).resolve(); assert key.is_file()
root.mkdir(); (root/'source').mkdir(); (root/'archive').mkdir(); (root/'empty').mkdir()
c['load'].update(project_id=e['PSG_TEST_PROJECT'],dataset_id=e['PSG_TEST_DATASET'],
 table_id=e['PSG_TEST_TABLE'],service_account_json=str(key))
p.write_text(yaml.safe_dump(c,sort_keys=False,allow_unicode=True))
PY
cp -a --reflink=never "$PSG_REFERENCE_2024/." "$PSG_COPY_ROOT/source/"
chmod -R u+rwX "$PSG_COPY_ROOT/source"
```

No usar enlaces físicos a originales o a la referencia. La copia mutable debe ser independiente. Crear el manifiesto inicial sobre las copias de entrada; no volver a calcular MD5 de archivados:

```bash
cat > "$PSG_EVIDENCE/capture_manifest.py" <<'PY'
import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve(); items=[]
for path in sorted(root.rglob('*')):
 if path.suffix.lower() not in ('.doc','.rtf'): continue
 item={'source':str(path.absolute()),'format':path.suffix.lower()[1:],'uuid_md5':None}
 if path.is_symlink():
  item['issue']='symlink'
 else:
  assert path.resolve().is_relative_to(root)
  try:
   item['bytes']=path.stat().st_size
   with path.open('rb') as stream: item['uuid_md5']=hashlib.file_digest(stream,'md5').hexdigest()
  except OSError as error: item['issue']=type(error).__name__
 items.append(item)
with Path(sys.argv[2]).open('x',encoding='utf-8') as target:
 json.dump(items,target,ensure_ascii=False,indent=2)
PY
.venv/bin/python "$PSG_EVIDENCE/capture_manifest.py" "$PSG_COPY_ROOT/source" "$PSG_EVIDENCE/input-manifest-initial.json"
```

El MD5 inicial predice el UUID de las filas aceptadas; documentos no legibles se registran como tales. Para el archivo final se contrastan rutas/evidencia de journal sin rehash. No mostrar nombres de pacientes ni campos clínicos en los informes compartidos.

### 5.2 Crear destinos independientes desde el YAML

Después de autorizar el acceso remoto de prueba:

```bash
.venv/bin/python - <<'PY'
import os,yaml
from google.cloud import bigquery
c=yaml.safe_load(open('0_declarations/psg.yaml')); x=c['load']
assert x['project_id']==os.environ['PSG_TEST_PROJECT']!='observatorio-ino-1'
client=bigquery.Client.from_service_account_json(x['service_account_json'],project=x['project_id'])
d=bigquery.Dataset(f"{x['project_id']}.{x['dataset_id']}"); d.location=os.environ['PSG_BQ_LOCATION']
client.create_dataset(d,exists_ok=True)
assert client.get_dataset(d.reference).location.upper()==d.location.upper()
types={'string':'STRING','int':'INT64','float':'FLOAT64','date':'DATE'}
schema=[bigquery.SchemaField(n,types[t],mode='NULLABLE') for n,t in c['schema']['load']['input']['columns'].items()]
for suffix in ('','_partial','_recovery'):
 table=bigquery.Table(f"{x['project_id']}.{x['dataset_id']}.{x['table_id']}{suffix}",schema=schema)
 client.create_table(table)  # Abortar si ya existe: no reutilizar una población desconocida.
 actual=client.get_table(table.reference)
 aliases={'FLOAT':'FLOAT64','INTEGER':'INT64','BOOLEAN':'BOOL'}
 signature=lambda fields:[(f.name,aliases.get(f.field_type,f.field_type),f.mode) for f in fields]
 assert signature(actual.schema)==signature(schema)
 assert actual.time_partitioning is None and actual.range_partitioning is None and not actual.clustering_fields
PY
```

No se consulta ni copia el esquema de PRD. Guardar identidad de dataset/tablas, región y firma del YAML; no credenciales en el informe.

### 5.3 Primera ejecución, lote vacío y reanudación confirmada

```bash
.venv/bin/python scripts/run_psg.py --input "$PSG_COPY_ROOT/source" \
  --archive-dest "$PSG_COPY_ROOT/archive" --mount "$PSG_DOC_MOUNT" \
  --table-id "$PSG_TEST_TABLE" | tee "$PSG_EVIDENCE/first.console"
export PSG_RUN_JSON="$(.venv/bin/python - <<'PY'
import os
from pathlib import Path
lines=(Path(os.environ['PSG_EVIDENCE'])/'first.console').read_text().splitlines()
print(next(line.split(': ',1)[1] for line in reversed(lines) if line.startswith('PSG ')))
PY
)"
export PSG_RUN_ID="$(.venv/bin/python -c 'import json,os; print(json.load(open(os.environ["PSG_RUN_JSON"]))["id"])')"
.venv/bin/python scripts/run_psg.py --resume "$PSG_RUN_ID" | tee "$PSG_EVIDENCE/resume-confirmed.console"
.venv/bin/python scripts/run_psg.py --input "$PSG_COPY_ROOT/empty" \
  --archive-dest "$PSG_COPY_ROOT/archive" --mount "$PSG_DOC_MOUNT" \
  --table-id "$PSG_TEST_TABLE" | tee "$PSG_EVIDENCE/empty.console"
```

Primera ejecución: esperar OK o WARNING, nunca ERROR aceptado tácitamente. Si no hay filas válidas, resolver población y rechazos antes de probar cargas. Reanudar una ejecución confirmada debe conservar job_id, cantidades y archivo; no crear trabajo. El lote vacío debe ser EMPTY, auditoría explícita OK/ADVERTENCIA, transformación/carga SKIPPED y cero trabajos nuevos. Registrar todos los IDs emitidos; no usar el último archivo por autodiscovery.

El segundo lote diario con documentos nuevos se ejecuta después de las comprobaciones iniciales, según 5.6 bis, manteniendo staging/estado. Una repetición documental sobre otro origen detecta UUID históricos y conserva copias duplicadas sin archivarlas otra vez. No volver a colocar copias bajo el mismo nombre de un original ya archivado: provocaría una colisión de inode que requiere revisión.

### 5.4 Repetición parcial y total de artefactos

Generar nuevos CSV desde el CSV crudo de la ejecución registrada, sin editarlo. Se requieren al menos dos filas aceptadas:

```bash
.venv/bin/python - <<'PY'
import os,json,pandas as pd
from pathlib import Path
r=json.load(open(os.environ['PSG_RUN_JSON']))
df=pd.read_csv(r['paths']['csv'],dtype='string',keep_default_na=False)
assert len(df)>=2
for name,frame in [('subset',df.sort_values('meta_uuid').iloc[:len(df)//2]),('combined',df),('repeat',df)]:
 target=Path('staging')/f'extract_psg_pt07_{name}.csv'
 assert not target.exists(); frame.to_csv(target,index=False)
PY
for name in subset combined repeat; do
 .venv/bin/python 2_transform/main.py --flow psg --yes \
   --input "staging/extract_psg_pt07_${name}.csv" \
   --output "staging/extract_psg_pt07_${name}_transformed.parquet"
 .venv/bin/python 3_load/main.py --flow psg --yes --table-id "${PSG_TEST_TABLE}_partial" \
   --input "staging/extract_psg_pt07_${name}_transformed.parquet" \
   --result-json "$PSG_EVIDENCE/${name}-load.json"
done
```

Si N es el conjunto de UUID del CSV original y S el subconjunto inicial: envíos esperados `|S|`, `|N−S|`, `0`; omisiones `0`, `|S|`, `|N|`. La tabla debe acabar con exactamente `|N|` filas y UUID únicos. En la repetición total no debe existir trabajo nuevo ni sobrescritura. Los JSON de resultado y `.load-state.json` permiten comprobarlo sin comparar datos clínicos en consola.

### 5.5 Interrupción controlada después de confirmar el trabajo remoto

Preparar otro Parquet con los mismos datos y nombre nuevo; usar exclusivamente la tabla `_recovery` inicialmente vacía. La inyección afecta al lanzador de prueba, no al código funcional:

```bash
cp --no-clobber "$(.venv/bin/python -c 'import os,json; print(json.load(open(os.environ["PSG_RUN_JSON"]))["paths"]["csv"])')" \
  staging/extract_psg_pt07_interrupt.csv
.venv/bin/python 2_transform/main.py --flow psg --yes \
  --input staging/extract_psg_pt07_interrupt.csv \
  --output staging/extract_psg_pt07_interrupt_transformed.parquet
cat > "$PSG_EVIDENCE/lose_load_response.py" <<'PY'
import os,sys,runpy
from pathlib import Path
from google.cloud import bigquery
original=bigquery.Client.load_table_from_dataframe
def lose(self,*args,**kwargs):
 job=original(self,*args,**kwargs)
 job.result()
 os._exit(77)  # Journal SUBMITTED previo; sin registrar confirmación ni mover el Parquet.
bigquery.Client.load_table_from_dataframe=lose
loader=Path(os.environ['PSG_CODE'])/'3_load/main.py'
sys.argv=[str(loader),*sys.argv[1:]]
runpy.run_path(str(loader),run_name='__main__')
PY
if .venv/bin/python "$PSG_EVIDENCE/lose_load_response.py" --flow psg --yes \
 --input staging/extract_psg_pt07_interrupt_transformed.parquet --table-id "${PSG_TEST_TABLE}_recovery"; then
 echo 'ABORTAR: no se produjo la interrupción prevista' >&2; exit 1
else
 code=$?; test "$code" -eq 77
fi
cp staging/extract_psg_pt07_interrupt_transformed.load-state.json "$PSG_EVIDENCE/submitted-before-resume.json"
.venv/bin/python 3_load/main.py --flow psg --yes --table-id "${PSG_TEST_TABLE}_recovery" \
  --input staging/extract_psg_pt07_interrupt_transformed.parquet \
  --result-json "$PSG_EVIDENCE/recovered-load.json"
```

Antes de reanudar, copiar a evidencia el journal SUBMITTED y registrar su job_id/attempt. La reanudación debe consultar ese mismo trabajo, confirmar `output_rows`, retirar solo el origen de Parquet y conservar `_loaded`, sin segundo job. No usar el lanzador de fallos fuera del laboratorio.

Para interrupciones anteriores, repetir en artefactos/copias nuevos e inventariados: detener un proceso local y registrar PID/etapa/journal antes de `--resume ID`; verificar el bloqueo de otro orquestador/CLI. No reiniciar WSL, desmontar el volumen ni llenar discos compartidos. Los fallos ENOSPC/EIO y las ventanas de enlace se cubren inicialmente con las pruebas sintéticas existentes. Si la interrupción deja inventario sin checkpoint, job ausente/desconocido o `recovery_blocked`, **el resultado aceptable es detenerse sin reenviar**, conservar evidencia y revisar; no fabricar el estado faltante.

### 5.6 Comprobación real de los trabajos y equivalencia

Después de los casos anteriores, con la misma cuenta de pruebas:

```bash
PYTHONPATH=1_extract:2_transform .venv/bin/python - <<'PY'
import os,json,hashlib,csv
from pathlib import Path
import pandas as pd,yaml
from google.cloud import bigquery
from google.cloud.bigquery import _pandas_helpers
from src.basal.procesar_basal import COMPLETENESS_FIELDS,_completeness
from psg.main import _load_pipeline_config
from psg.core.transforms import register_psg_operations
from transform_commons.engine import OperationRegistry,run_pipeline
from transform_commons.io import read_dataset
c=yaml.safe_load(open('0_declarations/psg.yaml')); x=c['load']
assert x['project_id']==os.environ['PSG_TEST_PROJECT']!='observatorio-ino-1'
client=bigquery.Client.from_service_account_json(x['service_account_json'],project=x['project_id'])
runs=[json.load(open(os.environ['PSG_RUN_JSON']))]
runs += [json.load(open(path)) for path in os.environ.get('PSG_EXTRA_RUN_JSONS','').split(os.pathsep) if path]
manifest={entry['source']:entry for path in Path(os.environ['PSG_EVIDENCE']).glob('input-manifest-*.json')
          for entry in json.loads(path.read_text())}
assert len(COMPLETENESS_FIELDS['doc'])==124 and len(COMPLETENESS_FIELDS['rtf'])==129
config=_load_pipeline_config(str(Path('0_declarations/psg.yaml').resolve()),[Path.cwd()])
registry=OperationRegistry(); register_psg_operations(registry)
frames=[]
for r in runs:
 if r['state']=='EMPTY': continue
 csv_path=Path(r['paths']['csv'])
 with csv_path.open(newline='',encoding='utf-8') as f: rows=list(csv.DictReader(f))
 for row in rows:
  kind=Path(row['meta_fuente']).suffix.lower().lstrip('.')
  assert float(row['meta_completitud_pct'])==float(_completeness(row,kind))
  assert row['meta_uuid']==manifest[row['meta_fuente']]['uuid_md5']
 expected=run_pipeline(config,registry,read_dataset(str(csv_path),config=config['input']))
 actual=pd.read_parquet(r['paths']['loaded'])
 pd.testing.assert_frame_equal(expected,actual,check_dtype=True,check_exact=True)
 frames.append(actual)
actual=pd.concat(frames,ignore_index=True).drop_duplicates('meta_uuid',keep='first')
from scripts.psg_state import file_evidence
for path in Path('staging/.psg-moves').glob('*.json'):
 item=json.loads(path.read_text())
 assert item['state']=='LOGGED' and not Path(item['source']).exists()
 assert item['uuid']==manifest[item['source']]['uuid_md5']
 assert file_evidence(item['destination'])==item['evidence']
types={'string':'STRING','int':'INT64','float':'FLOAT64','date':'DATE'}
schema=[bigquery.SchemaField(n,types[t]) for n,t in c['schema']['load']['input']['columns'].items()]
expected_rows={v['meta_uuid']:v for v in _pandas_helpers.dataframe_to_arrow(actual,schema).to_pylist()}
for suffix in os.environ.get('PSG_CHECK_SUFFIXES',',_partial,_recovery').split(','):
 table=f"{x['project_id']}.{x['dataset_id']}.{x['table_id']}{suffix}"
 values=[dict(row) for row in client.query(f'SELECT * FROM `{table}`').result()]
 assert len(values)==len(expected_rows) and len({v['meta_uuid'] for v in values})==len(values)
 assert {v['meta_uuid']:v for v in values}==expected_rows
for path in Path('staging').glob('*.load-state.json'):
 state=json.loads(path.read_text()); assert state['state']=='LOADED'
 if state['job_id'] is None:
  assert state['counts']['sent']==state['counts']['inserted']==0; continue
 identity=json.dumps([state['source'],state['artifact_sha256'],state['table'],state['attempt'],state['uuids']])
 assert state['job_id']=='psg_'+hashlib.sha256(identity.encode()).hexdigest()
 job=client.get_job(state['job_id'],project=x['project_id'],location=state['location'])
 assert job.state=='DONE' and not job.error_result
 assert str(job.destination)==state['table'] and job.write_disposition=='WRITE_APPEND'
 assert job.output_rows==state['counts']['sent']==state['counts']['inserted']
print('Equivalencia y trabajos verificados; filas:',len(expected_rows))
PY
```

No imprimir los DataFrame ni las filas remotas en el informe. Conservar únicamente resultados agregados y artefactos privados.

### 5.6 bis — Segundo lote diario y duplicados documentales

Reservar una copia autorizada 2024 adicional, no incluida en el lote inicial, como `PSG_REFERENCE_DAY2`. Debe contener al menos un UUID nuevo; los duplicados deliberados se contabilizan aparte. Ejecutar **después** de 5.6, pues la tabla principal crecerá. Las tablas partial/recovery conservan la población inicial.

```bash
: "${PSG_REFERENCE_DAY2:?referencia autorizada reservada para el segundo lote}"
.venv/bin/python - <<'PY'
import os
from pathlib import Path
root=Path(os.environ['PSG_COPY_ROOT']).resolve(); ref=Path(os.environ['PSG_REFERENCE_DAY2']).resolve()
assert ref.is_dir() and not (ref.is_relative_to(root) or root.is_relative_to(ref))
PY
mkdir "$PSG_COPY_ROOT/source_day2" "$PSG_COPY_ROOT/archive_day2"
cp -a --reflink=never "$PSG_REFERENCE_DAY2/." "$PSG_COPY_ROOT/source_day2/"
chmod -R u+rwX "$PSG_COPY_ROOT/source_day2"
.venv/bin/python "$PSG_EVIDENCE/capture_manifest.py" "$PSG_COPY_ROOT/source_day2" "$PSG_EVIDENCE/input-manifest-day2.json"
.venv/bin/python scripts/run_psg.py --input "$PSG_COPY_ROOT/source_day2" \
 --archive-dest "$PSG_COPY_ROOT/archive_day2" --mount "$PSG_DOC_MOUNT" \
 --table-id "$PSG_TEST_TABLE" | tee "$PSG_EVIDENCE/day2.console"
export PSG_EXTRA_RUN_JSONS="$(.venv/bin/python - <<'PY'
import os
from pathlib import Path
lines=(Path(os.environ['PSG_EVIDENCE'])/'day2.console').read_text().splitlines()
print(next(line.split(': ',1)[1] for line in reversed(lines) if line.startswith('PSG ')))
PY
)"
export PSG_CHECK_SUFFIXES=''
```

Reejecutar **solo la comprobación 5.6**: verificará la unión de los dos registros contra la tabla principal y todos sus jobs. No se repite la extracción ni se altera la referencia inicial. Esperar exactamente el incremento de UUID nuevos del segundo lote, sin duplicados. Si no hay un holdout disponible, no fingir este ensayo: registrar la limitación antes de cerrar E28.

Para el ensayo documental repetido, usar nuevas copias de la referencia inicial, conservando el origen histórico ya archivado:

```bash
mkdir "$PSG_COPY_ROOT/source_repeat" "$PSG_COPY_ROOT/archive_repeat"
cp -a --reflink=never "$PSG_REFERENCE_2024/." "$PSG_COPY_ROOT/source_repeat/"
chmod -R u+rwX "$PSG_COPY_ROOT/source_repeat"
.venv/bin/python scripts/run_psg.py --input "$PSG_COPY_ROOT/source_repeat" \
 --archive-dest "$PSG_COPY_ROOT/archive_repeat" --mount "$PSG_DOC_MOUNT" \
 --table-id "$PSG_TEST_TABLE" | tee "$PSG_EVIDENCE/document-repeat.console"
```

El histórico CSV debe reconocer los UUID aceptados del primer lote: cero filas nuevas/cargas, copias duplicadas conservadas en origen y rechazos nuevamente conciliados. El resultado debe ser EMPTY con auditoría explícita y sin trabajo nuevo. No reutilizar el nombre original bajo el mismo origen archivado.

### 5.7 Criterios cuantitativos de aceptación y cierre de E28

- Cero modificaciones a originales, referencia inmutable, archivos históricos y tablas productivas; evidencia del aislamiento y restricciones de la cuenta.
- 100 % de columnas, orden, tipos y registros esperados equivalentes CSV tipado/Parquet/tabla. Ceros iniciales, UUID, DATE/NULL y JSON exactos. Cero UUID duplicados en cada destino final; ninguna fila sobrescrita.
- Auditoría: `válidos = archivados + reintentos + fallos + rechazados + duplicados + errores técnicos`; `archivados ≤ filas nuevas ≤ archivados + fallos`. Para cerrar una carga: fallos de archivado, recorrido y procesamiento = 0. Rechazos individuales conciliados con suma de motivos y orígenes únicos, sin imponer tasa máxima inventada.
- En ejecución de un CSV: filas extraídas = transformadas; recibidos = omitidos + enviados; enviados = output_rows = insertados. Cero trabajos nuevos cuando enviados = 0 y tras reanudar una carga confirmada.
- 100 % de UUID de filas aceptadas conciliados con el manifiesto inicial y archivos del journal. Cero originales eliminados por rechazo o duplicado. Solo las copias aceptadas cambian a su archivo de laboratorio.
- Completitud recalculada por formato exacta a dos decimales; no umbral mínimo. NULL e incidencias coinciden con la transformación esperada; baja calidad no se convierte en bloqueo clínico.
- Fechas e IDs exactamente acordes con E18: NULL admitidos y trazados, sin imputación. Documentar fechas fuera de 2024 según la población seleccionada; no filtrar silenciosamente ni inventar coherencia clínica.
- Repetición parcial/total y recuperación cumplen los recuentos definidos. Los job_id reales coinciden con identidad/tabla/intento/subconjunto registrados. Cero reenvíos con resultado incierto y cero ejecuciones locales solapadas.
- Comparación con referencia local 2024: conjuntos UUID, filas y diferencias clasificadas y aprobadas. No exigir 9.080/9.083 sin demostrar que las poblaciones son las mismas. Si faltan copia/referencia o hay diferencias inexplicadas, E28 sigue pendiente.
- Medir duración por etapa y total, rechazos e incidencias. La aceptación temporal requiere ventana aprobada por el responsable; ningún umbral se ha supuesto aquí. Cierre requiere acta del ejecutor y del revisor con entorno, SHA, run_id, tablas, jobs, cantidades, incidencias y pendientes resueltos.

## 6. E29 — Integración y alcance Git

La [PR12](https://github.com/moafar/obsino-clisueno/pull/12), «Auditoría automática de cada extracción PSG», se consultó en modo lectura: **open, merged=false**; base `main` en `710460c`, cabecera `d6183164797c18f9b9ae8269119788568f979cec`. `d11abaf` es un merge local con padres `ecb62e3` y exactamente esa cabecera, y es ancestro de `5d5388c`. No hay una integración técnica adicional que realizar para incorporar esa rama al candidato.

La auditoría sigue invocada por extracción, persiste su informe, diferencia OK/ADVERTENCIA/ERROR y bloquea cuando corresponde. Sus modificaciones posteriores están trazadas por E05–E15, E16–E17 y E26; retirar MD5 repetido y controles matemáticos clínicos responde a decisiones aprobadas, no a pérdida accidental del PR. Las pruebas de auditoría y archivado actuales verifican el comportamiento resultante.

**Decisión aprobada:** promover la rama consolidada a `main` durante E30 y resolver después el estado de PR #12 en GitHub, sin una segunda fusión. La decisión se registró en `4ce3560` para el candidato consolidado `b79cd9a`. E29 queda pendiente de la resolución formal de la PR.

Fuera de la lógica PSG aparecen cambios mecánicos de imports en XPAP, DAM, ACTIGRAFIA, AUTOCPAP, CAPNOGRAFIA y POLIGRAFIA, todos originados por `ecb62e3` al separar `extract_commons`/`transform_commons`; no son nuevas funcionalidades de esos flujos. Los cambios locales ajenos enumerados en la sección 4 no se revierten ni se incluyen en el futuro artefacto. No se han realizado commit, push, merge, rebase ni fetch de Git; la consulta remota fue solo de metadatos de PR12.

## 7. E30 — Procedimiento de despliegue y reversión preparado

Esta sección conserva la preparación y el procedimiento previos al despliegue. Los resultados efectivos y el cierre formal están en la [sección 9](#9-resultados-productivos-y-cierre-formal-de-e30).

### Preparación confirmada por el responsable

| Comprobación | Resultado comunicado |
|---|---|
| Instalación previa al despliegue en PRD | v5.0.1 en `main`, commit `710460c` |
| Plataforma observada | Windows Server 2019 Standard, build 17763, con WSL1 |
| Entorno original de PRD | Python 3.12.3, pandas 3.1.1, PyArrow 26.0.1 y `pip check` satisfactorio antes de la prueba aislada |
| Inventario previo de dependencias | `/home/datosino/clisueno_prd_requirements_pre_v6.txt` |
| Entrada habitual | `/mnt/e/RESULTADOS` |
| Archivado | `/mnt/e/RESULTADOS_OBSERVATORIO` |
| Reprocesamiento | `/mnt/e/RESULTADOS_OBSERVATORIO_REPROCESO` |
| Disposición de rutas | Tres directorios reorganizados, aprobados y verificados como disjuntos, en el mismo dispositivo lógico |
| Inventario tras el traslado | 34.976 archivos, de los cuales 34.946 son DOC o RTF, con 40 GB ocupados |
| Autenticación BigQuery | Satisfactoria |
| Tabla productiva | `observatorio-ino-1.clisueno.tbl_psg_prd`, 158 columnas, 34.940 registros, región `us-central1` |
| Cotejo de esquema realizado | Los 157 campos del YAML antiguo coinciden exactamente. `meta_incidencias_calidad` ya existe como `STRING NULLABLE` |
| Cotejo definitivo del candidato | El operador confirmó coincidencia exacta de los 158 campos del YAML v6.0.0 con el esquema físico productivo. Sin migración necesaria |

El inventario posterior es una referencia para E30. No existe una comparación exhaustiva anterior y posterior al traslado. Estos resultados se incorporan como evidencia comunicada por el responsable.

### Compatibilidad funcional observada en WSL1

El operador probó el candidato `653c3e8` en un entorno aislado de PRD, sin cambiar el repositorio operativo ni efectuar cargas reales en BigQuery.

| Comprobación | Resultado comunicado |
|---|---|
| Enlaces físicos e identidad por inode en DrvFs | OK |
| `fsync` de archivos y directorios en LXFS y DrvFs | OK |
| Exclusión mutua con `flock` | OK |
| Sustitución con `os.replace` | OK |
| Liberación de bloqueos tras SIGKILL | OK |
| Herencia de bloqueos y recuperación del pipeline | OK |

Los resultados describen la configuración y los escenarios ensayados. La durabilidad ante cortes eléctricos y fallos del sistema operativo queda fuera de la evidencia. El 29/11/2026 el responsable aprobó WSL1 como entorno de producción para v6.0.0, en revisión de E04. La aprobación se limita a Windows Server 2019 Standard, build 17763, con WSL1, DrvFs/NTFS para originales y archivados, LXFS para repositorio, staging y estados, Python 3.12.3 y las 72 dependencias fijadas en `constraints.txt`. La base funcional es el resultado de 159/159 pruebas. Esta decisión no autoriza el despliegue.

### Incidencia de dependencias e instalación limpia

La primera suite de carga en el entorno original de PRD, con pandas 3.1.1 y PyArrow 26.0.1, presentó 19 errores y 4 fallos de aserción. La causa principal observada fue la aparición del tipo Arrow `large_string`, incompatible con el contrato estricto de Parquet. El operador resolvió la incidencia con pandas 2.3.3 y PyArrow 23.0.1, alineó otras dependencias principales con DEV y obtuvo 72 restricciones a partir del informe JSON del resolvedor de pip, excluyendo dependencias residuales.

En un entorno virtual completamente limpio instalado con esas restricciones, el operador confirmó `pip check` satisfactorio y **159/159 pruebas**: extracción 81/81, transformación 21/21, carga simulada 36/36 y orquestación e integración 21/21. Se reproducen las versiones del conjunto ensayado. La instalación depende de la disponibilidad de distribuciones compatibles para la plataforma y Python.

Desde la raíz del candidato, con el entorno virtual limpio activo:

```bash
python -m pip install \
    -c constraints.txt \
    -r 1_extract/requirements.txt \
    -r 2_transform/requirements.txt \
    -r 3_load/requirements.txt
python -m pip check
```

El archivo `constraints.txt` usa UTF-8, saltos LF y salto final. SHA-256 verificado: `9fd66feaa9a7605232dfce3cc0d451f07b0265bf482dfbfba6d326d7556ad3e4`.

### Evidencias adicionales de preparación comunicadas por el operador

**Ensayo sintético de reversión del entorno virtual.** Se validó el intérprete base `/home/datosino/python312/bin/python3.12` (Python 3.12.3) y se sustituyó el entorno virtual sintético. Un fallo deliberado de instalación interrumpió correctamente el procedimiento. El entorno anterior se restauró con éxito, `pip check` fue satisfactorio y se verificó por SHA-256 la integridad del marcador original. El ensayo acredita la secuencia de reversión en el escenario sintético.

**Conciliación productiva.** Los cuatro CSV principales sumaban 34.940 registros con 34.940 UUID válidos y únicos. Sus UUID coincidieron exactamente con los de BigQuery, con cero duplicados y cero diferencias entre conjuntos. Estos lotes no requieren nuevas inserciones. En el momento de la comprobación no se detectaron procesos locales del pipeline y la cuenta de servicio no veía trabajos `PENDING` ni `RUNNING`. La comparación de UUID no acredita la equivalencia de los valores clínicos. La visibilidad de trabajos se limita a la cuenta de servicio utilizada.

**Respaldo previo al despliegue.** El archivo `/mnt/e/BACKUPS_OBSERVATORIO/clisueno2_pre_v600_20261128_201435.tar.gz` ocupa 92 MB comprimidos. Se verificaron su SHA-256 y su integridad gzip. Incluye Git, staging y logs. El entorno virtual y las credenciales quedaron excluidos. La comprobación recursiva confirmó las ACL NTFS restringidas a `SYSTEM`, `Administradores` y `TERMINAL\Administrador`. La restauración aislada fue satisfactoria, con `git fsck --full` correcto, commit `710460c` y staging y logs sin diferencias respecto a PRD. Este respaldo local no protege frente a un fallo físico del servidor.

### Requisitos y condiciones de aborto

E28 está cerrada. El marcador v6.0.1 y las rutas disjuntas están aprobados. El cotejo definitivo del esquema está confirmado. WSL1 está aprobado dentro del alcance validado. El ensayo sintético de reversión del entorno virtual y la restauración aislada del respaldo fueron satisfactorios. Para desplegar todavía se requiere la autorización de E30, el SHA exacto publicado en main, responsables y ventana confirmados. La resolución formal de PR #12 sigue a la promoción. No habilitar programación E32. Confirmar WSL1, NTFS documental vía DrvFs, LXFS para repositorio, staging y estado, catdoc y versiones del entorno ensayado. La clave PRD se administra localmente fuera de Git con permisos mínimos; no copiar la clave DEV ni incluirla en backups públicos.

Abortar ante árbol Git operativo modificado, SHA no aprobado, esquema distinto, falta de montaje/espacio/permisos, procesos antiguos activos, jobs inciertos sin reconciliar, ausencia de backup/evidencia o cualquier diferencia inexplicada de E28. El cotejo exacto comunicado no exige migración. Al abrir la ventana autorizada, repetir las comprobaciones de procesos locales, trabajos remotos visibles para la cuenta de servicio, esquema físico y espacio disponible. Abortar si alguna incumple los requisitos de la ventana. No ejecutar ALTER, MERGE, DELETE ni TRUNCATE como parte de este procedimiento.

### Preparación del candidato y promoción pendiente

1. Fijar y revisar la lista de archivos del candidato, excluyendo logs, datos, credenciales, ADS y el espacio ajeno de `docs/refactoring-proposal.md`.
2. Vincular el SHA definitivo del candidato con la evidencia de E28. El incremento MAJOR, el marcador visual y el CHANGELOG ya están preparados. Tras autorizar E30, revisar y promover el commit a main mediante el flujo Git establecido. Resolver formalmente PR #12 después de promover.
3. Verificar el SHA-256 de `constraints.txt`. Usar el respaldo verificado y el inventario previo de PRD como evidencia de preparación de la reversión. Conservar el SHA previo, la configuración local y el entorno anterior durante el cambio. El responsable confirmó `710460c` como SHA instalado antes de v6.0.0. Volver a comprobarlo al abrir la ventana de E30.

### Aplicación controlada en PRD, solo en una sesión autorizada

Mantener la ruta operativa `~/obsino/clisueno2` y staging en su ubicación canónica; los journals contienen rutas absolutas e identidad de inode. No desplegar sobre un directorio nuevo copiando estados y suponiendo que siguen válidos. Detener/coordinar invocaciones manuales y cualquier automatización externa de PSG/XPAP antes de cambiar código o entorno; el software antiguo puede no respetar el bloqueo nuevo.

Comandos de promoción futura, con SHA y ventana aprobados y sin procesos activos. Ejecutar el bloque completo. Fijar `PSG_PYTHON` a la ruta absoluta del intérprete base de PRD:

```bash
(
set -euo pipefail
cd "$HOME/obsino/clisueno2"
: "${PSG_RELEASE_SHA:?commit exacto aprobado en main}"
: "${PSG_DEPLOY_ID:?identificador de ventana aprobado}"
: "${PSG_PROD_MOUNT:?montaje documental aprobado}"
: "${PSG_PYTHON:?ruta absoluta del intérprete base de PRD}"
case "$PSG_PYTHON" in /*) ;; *) exit 1 ;; esac
psg_python="$(realpath -e -- "$PSG_PYTHON")"
case "$psg_python" in "$(pwd -P)/.venv/"*) exit 1 ;; esac
test "$("$psg_python" --version)" = "Python 3.12.3"
test "$(git branch --show-current)" = main
git diff --exit-code
git diff --cached --exit-code
# Revisar por separado archivos sin seguimiento; no borrarlos ni incorporarlos automáticamente.
git status --short
export PSG_PREVIOUS_SHA="$(git rev-parse HEAD)"
# Conservar ese SHA, configuración y estados en evidencia privada antes de seguir.
flock -n staging/.psg-run.lock -c 'echo "Bloqueo global disponible"'
git fetch origin main
test "$(git rev-parse FETCH_HEAD)" = "$PSG_RELEASE_SHA"
git merge --ff-only FETCH_HEAD
printf '%s\n' '9fd66feaa9a7605232dfce3cc0d451f07b0265bf482dfbfba6d326d7556ad3e4  constraints.txt' | sha256sum --check
test -d .venv
test ! -L .venv
test ! -e ".venv.before-${PSG_DEPLOY_ID}"
test ! -L ".venv.before-${PSG_DEPLOY_ID}"
mv -T -- .venv ".venv.before-${PSG_DEPLOY_ID}"
"$psg_python" -m venv .venv
.venv/bin/python -m pip install \
    -c constraints.txt \
    -r 1_extract/requirements.txt \
    -r 2_transform/requirements.txt \
    -r 3_load/requirements.txt
.venv/bin/python -m pip check
command -v catdoc
mountpoint "$PSG_PROD_MOUNT"
findmnt -T staging
)
```

Si falla la creación, la instalación o `pip check`, el bloque termina y la operación sigue detenida. Si ya se movió el entorno anterior, aplicar la restauración de la sección Reversión antes de reanudar el servicio.

La coordinación de mantenimiento debe mantenerse durante toda la aplicación; la comprobación `flock` por sí sola no detiene invocaciones antiguas. No mover ni limpiar staging, journals, CSV históricos, archivos NTFS ni claves. Una copia de seguridad no autoriza a restaurar inodes nuevos sobre journals activos: ante desastre se debe reconciliar, no reanudar a ciegas.

Comprobaciones de rutas tras autorización, antes de procesar documentos:

```bash
: "${PSG_PROD_INPUT:?origen disjunto aprobado}"
: "${PSG_PROD_ARCHIVE:?archivo NTFS aprobado}"
.venv/bin/python - <<'PY'
import os,yaml
from pathlib import Path
from scripts.run_psg import preflight
c=yaml.safe_load(open('0_declarations/psg.yaml'))
preflight(Path(os.environ['PSG_PROD_INPUT']).resolve(),Path(os.environ['PSG_PROD_ARCHIVE']).resolve(),
          Path(os.environ['PSG_PROD_MOUNT']).resolve(),Path('staging').resolve(),
          Path(c['load']['service_account_json']).resolve())
PY
.venv/bin/python 1_extract/main.py --flow psg --input "$PSG_PROD_INPUT" \
 --archive-dest "$PSG_PROD_ARCHIVE" --output-dir "$PWD/staging" --dry-run
```

Comprobar el esquema productivo **en lectura tras autorización**, reutilizando `load_schema`, `build_bq_schema` y `validate_target_schema` del cargador; exigir los 158 campos NULLABLE en orden y ausencia de particionamiento/clustering acordada. Comparar clave/tabla/proyecto configurados con el acta; no mostrar la clave. Probar `--help`, extracción `--dry-run` sobre rutas aprobadas y un lote vacío aislado. Repetir una prueba controlada con documentos sintéticos en carpetas NTFS de laboratorio y destino BigQuery de prueba desde el entorno instalado, con el protocolo E28. Solo después de conformidad permitir un primer lote operacional autorizado y verificar sus cantidades, job_id, archivado, estados y ausencia de solapamiento. Ninguna tarea diaria se programa aquí.

### Reversión

Ante un fallo: detener entradas nuevas, conservar el registro/logs/artefactos y el job_id; consultar el trabajo antes de decidir cualquier reintento. No eliminar filas ni revertir una carga remota con SQL improvisado. Si se desconoce su resultado, no volver a lanzar v5 ni otro lote al destino.

La reversión de código debe prepararse/revisarse en DEV como **un nuevo commit de reversión sobre main**, sin reset ni rebase de la historia. Su SHA aprobado `PSG_ROLLBACK_SHA` se promueve igual que el release:

```bash
# Solo tras aprobar/publicar el commit de reversión y con operación detenida.
(
set -euo pipefail
cd "$HOME/obsino/clisueno2"
: "${PSG_ROLLBACK_SHA:?SHA de reversión aprobado en main}"
git fetch origin main
test "$(git rev-parse FETCH_HEAD)" = "$PSG_ROLLBACK_SHA"
git merge --ff-only FETCH_HEAD
)
```

Si el entorno anterior se movió, restaurarlo con el mismo `PSG_DEPLOY_ID`, incluso si la creación dejó `.venv` ausente o incompleto. El entorno restaurado debe pasar `pip check`:

```bash
(
set -euo pipefail
cd "$HOME/obsino/clisueno2"
: "${PSG_DEPLOY_ID:?identificador usado al sustituir el entorno}"
test -d ".venv.before-${PSG_DEPLOY_ID}"
if [ -e .venv ] || [ -L .venv ]; then
    test ! -e ".venv.failed-${PSG_DEPLOY_ID}"
    test ! -L ".venv.failed-${PSG_DEPLOY_ID}"
    mv -T -- .venv ".venv.failed-${PSG_DEPLOY_ID}"
fi
mv -T -- ".venv.before-${PSG_DEPLOY_ID}" .venv
.venv/bin/python -m pip check
)
```

Restaurar la configuración local aprobada sin sustituir estados ni originales. **v5.0.1 no entiende la salida Parquet ni los journals nuevos:** volver al código antiguo no autoriza a procesar sus artefactos ni a continuar un lote v6. La operación permanecerá detenida hasta reconciliar cargas y definir qué versión puede completar cada ejecución. El esquema ampliado y las filas ya cargadas se conservan; cualquier reversión de datos requiere otro plan y autorización. Comprobar XPAP por su ruta XLSX antes de reabrirlo. El responsable acepta por escrito el estado final antes de salir de mantenimiento.

Comprobación exacta de esquema tras la autorización de PRD (solo lectura de metadatos):

```bash
: "${PSG_PROD_TABLE_FQN:?destino productivo confirmado en el acta}"
.venv/bin/python - <<'PY'
import os,sys,importlib.util
from pathlib import Path
from google.cloud import bigquery
spec=importlib.util.spec_from_file_location('release_load',Path('3_load/main.py'))
loader=importlib.util.module_from_spec(spec); sys.modules[spec.name]=loader; spec.loader.exec_module(loader)
c=loader.load_runtime_config(Path('0_declarations/psg.yaml'),Path('staging/metadata-only.parquet'))
assert c.table_fqn==os.environ['PSG_PROD_TABLE_FQN']
schema=loader.build_bq_schema(loader.load_schema(c.schema_yaml_path,c.schema_path_in_yaml))
client=bigquery.Client.from_service_account_json(c.service_account_json,project=c.project_id)
loader.validate_target_schema(client,c.table_fqn,schema)
table=client.get_table(c.table_fqn)
assert table.time_partitioning is None and table.range_partitioning is None and not table.clustering_fields
print('Esquema conforme:',len(schema),'columnas')
PY
```

## 8. Versión MAJOR aprobada y transición

El responsable aprobó **v6.0.0** por las incompatibilidades de PSG con v5.0.1. La salida intermedia cambia de XLSX a Parquet y el esquema tipado pasa de 157 a 158 campos con `meta_incidencias_calidad`. También cambian los denominadores de completitud y los requisitos de invocación y reanudación. XPAP conserva su contrato.

La transición requiere actualizar consumidores y comandos de carga a Parquet, usar las rutas documentales explícitas aprobadas, revalidar el esquema ya cotejado al abrir la ventana y reconciliar trabajos pendientes antes del cambio. Conservar los CSV crudos de 159 campos, XLSX históricos y journals. El UUID documental sigue basado en el MD5 inicial y se conserva el contrato de compatibilidad histórica de v5.0.1. Las ejecuciones antiguas pueden requerir revisión manual antes de reanudarse.

El cambio de nombre del marcador es visual y coincide con la cabecera de `CHANGELOG.md`. **v6.0.1 es el PATCH instalado en PRD.** v6.0.0 (`9dbaef0`) fue la versión productiva anterior.

### Ajuste puntual previo a E28 — rutas explícitas

El extractor PSG exige `--input` y `--archive-dest` en modo normal/test, incluso si un YAML antiguo tiene valores. El modo test exige además `--protected-root` repetible y conserva el marcador y aislamiento. Ejemplo de comprobación sobre copias, antes del ensayo operativo normal:

```bash
# La raíz del test y sus directorios deben estar preparados fuera de las raíces protegidas.
.venv/bin/python 1_extract/main.py --flow psg --mode test --dry-run \
 --test-root /ruta/raiz-test --input /ruta/raiz-test/entrada \
 --archive-dest /ruta/raiz-test/archivo --output-dir /ruta/raiz-test/csv \
 --protected-root /ruta/documental-protegida --protected-root /otra/raiz-protegida
```

No se cambia la reanudación del orquestador: obtiene origen/archivo/montaje del registro original. Los directorios son disjuntos tanto en la CLI independiente como en el orquestador. Staging y logs ordinarios siguen relativos al repositorio; XPAP mantiene sus defaults. Este ajuste no completa E28 ni añade una evolución.

Validación del ajuste: 43 pruebas afectadas satisfactorias (38 de `test_psg_archiving` y 5 de CLI compartida, integración sintética y reanudación/disyunción del orquestador). El protocolo se revisó con bash -n y ast.parse, sin ejecutarlo. No se repitieron las suites de transformación/carga ajenas al ajuste; no se usaron datos reales ni BigQuery.


### Corrección de calidad de fechas PSG tras el despliegue

En PRD, v6.0.0 (`9dbaef0`) superó 159/159 pruebas según el responsable. En el lote histórico de 2023 se extrajeron 7.626 registros con cero errores de procesamiento y archivado. La auditoría contó cinco fechas inválidas y una ausente. Los valores inválidos fueron `11-13-2023` (tres filas) y `11-15-2023` (dos filas). El control `Fechas` los contó como advertencia, pero `Tipos YAML` volvió a clasificarlos como error. Por su parte, `pd.to_datetime(..., dayfirst=True, format="mixed")` aceptaba esas cadenas como mes-día-año.

La política aprobada conserva las fechas inválidas y ausentes como NULL con su incidencia en BigQuery. Se mantiene el valor original en el CSV y en `meta_incidencias_calidad`. El analizador compartido aplica el calendario y admite los formatos `AAAA-MM-DD`, `AAAA/MM/DD`, `DD-MM-AAAA`, `DD/MM/AAAA`, `DD-MM-AA` y `DD/MM/AA`, con día o mes de uno o dos dígitos. El rango a medianoche debe ser representable en `timestamp[ns]` del Parquet. No se intenta una interpretación estadounidense ni se deducen fechas del nombre del archivo. Los casos se revisarán en E33.

#### Continuar con el CSV de 2023 ya generado

Tras aprobar e instalar la corrección, localizar por ruta explícita el CSV y el log originales del lote. Conservar ambos y registrar la huella SHA-256 del CSV. Si se desea preservar también el informe inicial, copiar el log a una carpeta de evidencias con nombre distinto y usar esa copia al reauditar. Pasar a la auditoría las mismas raíces de entrada y archivo que se usaron en la extracción de 2023. El auditor genera su informe junto al log y no ejecuta extracción ni archivado.

Desde la raíz del repositorio, definir `PSG_2023_CSV`, `PSG_2023_LOG`, `PSG_2023_SOURCE`, `PSG_2023_ARCHIVE` y `PSG_2023_PARQUET`. El destino Parquet debe ser nuevo, dentro del staging canónico y con nombre `extract_psg_*_transformed.parquet`.

```bash
(
set -euo pipefail
sha256sum -- "$PSG_2023_CSV"
PYTHONPATH=1_extract .venv/bin/python -m extract_commons.auditoria_psg --input "$PSG_2023_CSV" \
    --log "$PSG_2023_LOG" --source "$PSG_2023_SOURCE" --archive "$PSG_2023_ARCHIVE"
)
```

Revisar el informe antes de transformar. Debe conciliar 7.626 filas y presentar el aviso de cinco fechas inválidas y una ausente, sin errores técnicos bloqueantes.

```bash
.venv/bin/python 2_transform/main.py --flow psg --input "$PSG_2023_CSV" \
    --output "$PSG_2023_PARQUET"
```

Comprobar que CSV y Parquet contienen los mismos 7.626 UUID únicos, la huella del CSV es la registrada y el Parquet conserva cinco `fecha_invalida` y una `fecha_ausente` en filas con fecha NULL, con los valores originales correspondientes. Detenerse si falla la conciliación. Con autorización de carga, usar la CLI con confirmación y su deduplicación por UUID.

```bash
.venv/bin/python 3_load/main.py --flow psg --input "$PSG_2023_PARQUET"
```

Conciliar recibidos, omitidos e insertados con el journal y el resultado de carga. Los UUID existentes se omiten, por lo que esta vía no corrige filas ya cargadas. Conservar el CSV crudo, el informe y el journal. No reiniciar la extracción ni lanzar una ejecución nueva o una reanudación que vuelva a recorrer el origen para este lote.

Validación en DEV: 161/161 pruebas satisfactorias (82 de extracción y auditoría, 22 de transformación, 36 de carga y 21 de orquestación e integración), incluidas las regresiones XPAP. Una prueba integrada reproduce las cinco fechas inválidas y la ausencia, verifica que el flujo automático continúa y comprueba los seis NULL y sus incidencias en la carga simulada.

**Versionado aprobado:** PATCH v6.0.1. Corrige una discrepancia de validación y aplica la tolerancia aprobada sin migración de esquema ni cambio del formato del CSV o Parquet. En esa etapa E29 y E30 permanecían abiertas.


## 9. Resultados productivos y cierre formal de E30

### Despliegue y regresión

El responsable confirmó la publicación de v6.0.1 en `main` y su instalación en PRD por fast-forward al commit `7351172f5795a4768e4b2c8e465ec50784ac22a6`. Se verificaron WSL1, Python 3.12.3 y las 72 dependencias fijadas en `constraints.txt`. La regresión productiva completó **161/161 pruebas**. La suite de transformación requirió añadir temporalmente la raíz del repositorio a `PYTHONPATH`. Una comprobación posterior confirmó que la CLI ordinaria funciona sin ese ajuste.

### Extracción histórica de 2023

| Control | Resultado |
|---|---:|
| Documentos examinados | 10.488 |
| DOC | 7.726 |
| RTF | 2.751 |
| DOCX descartados | 11 |
| Rechazos con motivo `NO_PSG_BASAL` | 2.845 (todos los rechazos) |
| Duplicados | 6 |
| Registros extraídos y documentos archivados | 7.626 |
| Fallos de archivado, recorrido y procesamiento | 0 en cada categoría |
| Duración de extracción | 11.019,99 s |
| Completitud media | 95,80 % |
| Completitud mediana | 98,39 % |

Los 10.477 DOC y RTF se concilian como 7.626 extraídos, 2.845 rechazados y 6 duplicados. Los 11 DOCX descartados completan el inventario de 10.488.

### Reauditoría, transformación y carga

| Auditoría | OK | Advertencias | Errores |
|---|---:|---:|---:|
| Inicial en v6.0.0 | 12 | 2 | 1 |
| Reauditoría en v6.0.1 | 13 | 2 | 0 |

Se preservó el CSV original y se verificó su integridad mediante SHA-256. La reauditoría reutilizó ese CSV. No se repitió la extracción ni se volvieron a mover los documentos. Cinco fechas inválidas y una ausente se convirtieron a NULL. Se registraron 53 identificadores ausentes y 59 incidencias de calidad en total.

El CSV de 7.626 registros y 159 columnas produjo un Parquet de 7.626 registros y 158 columnas, con coincidencia exacta de UUID. La carga autorizada en `observatorio-ino-1.clisueno.tbl_psg_prd` se ejecutó en modo `WRITE_APPEND`.

| Recibidos | Omitidos | Enviados | Insertados |
|---:|---:|---:|---:|
| 7.626 | 0 | 7.626 | 7.626 |

### Conciliación independiente final

| Control | Resultado |
|---|---:|
| Registros totales en BigQuery | 42.566 |
| UUID únicos | 42.566 |
| Duplicados globales | 0 |
| Registros del lote localizados | 7.626/7.626 |
| UUID del lote ausentes | 0 |
| Fechas nulas del lote | 6 |
| Diferencias Parquet–BigQuery en fechas | 0 |
| Diferencias Parquet–BigQuery en incidencias | 0 |

### Alcance y aceptación formal

La conciliación verificó identidad, recuentos, fechas e incidencias. No constituye una comparación exhaustiva de los 158 campos clínicos. El procesamiento productivo de 2023 se realizó en tres fases independientes: extracción con auditoría, transformación y carga. La continuidad automática ante fechas inválidas se comprobó por separado mediante pruebas integradas con carga simulada.

El 29/11/2026, el responsable aceptó formalmente el cierre de E30 tras la instalación verificada de v6.0.1, la regresión satisfactoria, la carga autorizada y la conciliación del lote completo. La preparación de reversión quedó documentada en la sección 7. La siguiente acción de PT07 es resolver formalmente la PR #12 (E29).

E32 mantiene pendiente la validación operativa del orquestador completo antes de habilitar la programación automática. E33 conserva el seguimiento de las incidencias de calidad.
