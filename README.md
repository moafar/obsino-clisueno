# clisueno ETL

## Guía rápida de ejecución

Contexto: ejecutar desde la raíz del repo con entorno virtual activo.

```bash
source .venv/bin/activate

# PSG: rutas y destino explícitos; este comando procesa y mueve documentos.
.venv/bin/python scripts/run_psg.py --input /ruta/origen \
  --archive-dest /ruta/archivo --mount /mnt/letra --table-id TABLA_AUTORIZADA

# Reanudación explícita de la misma ejecución.
.venv/bin/python scripts/run_psg.py --resume ID_EJECUCION
```

PSG conserva CSV crudo y publica Parquet tipado (PyArrow/Snappy). Documentos y archivo
permanecen en NTFS. Staging y estados se guardan en el sistema de archivos Linux de WSL. XPAP mantiene XLSX.
**v6.2.0** está desplegada en PRD (`83ce0fd73703fb2490cd7401c962e9433d540e78`) desde el 20/12/2026, tras la fusión de [PR #16](https://github.com/moafar/obsino-clisueno/pull/16). La réplica de auditoría hacia PostgreSQL está configurada y su conexión verificada; la primera ejecución diaria productiva está prevista para el 21/12/2026 a las 03:00 Colombia, sin ejecución ni fila central real verificadas todavía. E32 sigue abierta. Consulta el [CHANGELOG](CHANGELOG.md), el [TODO](TODO.md), el [diseño y operación E32](docs/e32_operacion_diaria_psg.md) y [E32 — auditoría PostgreSQL](docs/e32_auditoria_postgres.md). **Candidato v6.3.0** preparado para promoción independiente: refresco opt-in de [disponibilidad PSG](docs/e32_disponibilidad_psg.md) validado en DEV y WSL1, pendiente de promoción a main y despliegue.

Proyecto ETL modular para procesamiento clínico de estudios de sueño, organizado en tres capas independientes:

- `1_extract`: extracción y estandarización inicial desde fuentes de documentos.
- `2_transform`: transformación declarativa por pipeline de dominio (ej. `subproceso_respiratorio`, `subproceso_actigrafia`).
- `3_load`: carga manual controlada a BigQuery con validaciones previas.
- `0_declarations`: contratos compartidos (schemas/metadata) reutilizables entre capas.

Flows disponibles actualmente: `psg`, `xpap`.

## Arquitectura general

```text
clisueno/
    1_extract/
    2_transform/
    3_load/
    0_declarations/
```

## 1) Capa `extract`

Responsabilidad:

- Leer fuentes de entrada (reportes/documentos por flujo).
- Extraer campos relevantes y normalizarlos a una salida tabular base.
- Registrar rechazos individuales y advertencias; detener PSG ante errores técnicos bloqueantes.

Entrada/salida esperada:

- Entrada: carpetas de archivos clínicos por flujo.
- Salida: datasets estructurados para alimentar `transform`.

Referencia de detalle:

- `1_extract/README.md`

## 2) Capa `transform`

Responsabilidad:

- Aplicar reglas declarativas (schema + steps) para convertir datasets base en datasets analíticos.
- Validar esquema de entrada y salida.
- Ejecutar pipelines por subdominio clínico (ej. `subproceso_respiratorio`, `subproceso_actigrafia`).

Entrada/salida esperada:

- Entrada: dataset estructurado desde `extract`.
- Salida: dataset transformado listo para `load`.

Referencia de detalle:

- `2_transform/README.md`

## 3) Capa `load`

Responsabilidad:

- Cargar manualmente a BigQuery con control de ejecución por consola.
- Mostrar configuración y confirmar por defecto; el orquestador PSG usa el modo no interactivo explícito.
- Validar duplicados internos; PSG omite UUID ya existentes, concilia `output_rows` y recupera cargas inciertas mediante journals.

Entrada/salida esperada:

- Entrada: archivos tabulares finales + configuración YAML por flujo.
- Salida: inserción en tabla BigQuery objetivo.

Referencia de detalle:

- `3_load/README.md`

## 4) Capa `declarations`

Responsabilidad:

- Centralizar contratos compartidos de schema por subproceso.
- Mantener consistencia entre `transform.output` y `load.input`.
- Evitar duplicación de definiciones YAML entre capas.

Referencia de detalle:

- `0_declarations/README.md`

## Flujo operativo end-to-end

La orquestación PSG por lote usa `scripts/run_psg.py`, que incluye la auditoría dentro de extracción, enlaza rutas explícitas y conserva un registro JSON por ejecución. El supervisor diario `scripts/run_psg_daily.py` selecciona mes anterior/actual, mantiene la exclusión y reanuda lotes propios cuando existe evidencia segura. Su bitácora se guarda en `logs/psg_daily/`. El instalador Windows registra la tarea deshabilitada; habilitarla requiere autorización y validación del entorno. Véase [E32](docs/e32_operacion_diaria_psg.md). La ejecución manual por capas sigue disponible:

1. Ejecutar `1_extract` para generar dataset base en `staging/` con nombre `extract_<flow>_YYYY-MM-DD_HH-MM.csv`.

2. Ejecutar `2_transform` para leer automáticamente desde `staging/` (filtrando por `extract_<flow>_...`) y generar salida con el sufijo `_transformed`.

3. Ejecutar `3_load` para tomar el archivo `..._transformed` desde `staging/` (por `--input` o autodiscovery), cargar en BigQuery y renombrar a `..._transformed_loaded` en la misma carpeta.

Comandos base:

```bash
# Desde 1_extract/
python3 main.py --flow psg --input /ruta/de/la/carpeta

# Desde raíz del proyecto
./.venv/bin/python 2_transform/main.py --flow <subproceso_ejemplo> --dry-run
./.venv/bin/python 3_load/main.py --flow psg --table-id TABLA_AUTORIZADA --input staging/extract_psg_YYYY-MM-DD_HH-MM_transformed.parquet
# Alternativa posicional para load
./.venv/bin/python 3_load/main.py --flow psg --table-id TABLA_AUTORIZADA staging/extract_psg_YYYY-MM-DD_HH-MM_transformed.parquet
```

Modos de ejecución relevantes:

- `1_extract`: PSG siempre procesa y audita; `--dry-run` no ejecuta el procesamiento. Las opciones de unificación y `--no-process` corresponden al flujo XPAP.
- `2_transform`: ejecución por archivo o autodiscovery en `staging/` filtrando por flow; `--dry-run` sin escritura.
- `3_load`: ejecución manual por `--flow` con confirmación previa; PSG admite `--yes`, preservando el bloqueo compartido y el journal de carga.

Chuleta rápida:

| Capa | Comando ejemplo | Efecto |
|---|---|---|
| `extract` | `python3 main.py --flow <subproceso_ejemplo> --input /ruta/de/la/carpeta` *(desde `1_extract/`)* | Procesa + unifica (default). |
| `transform` | `./.venv/bin/python 2_transform/main.py --flow <subproceso_ejemplo> --dry-run` | Valida y transforma sin escribir salida. |
| `load` | `./.venv/bin/python 3_load/main.py --flow psg --table-id TABLA_AUTORIZADA --input staging/extract_psg_YYYY-MM-DD_HH-MM_transformed.parquet` | Carga manual con confirmación previa. |
| `load` (posicional) | `./.venv/bin/python 3_load/main.py --flow psg --table-id TABLA_AUTORIZADA staging/extract_psg_YYYY-MM-DD_HH-MM_transformed.parquet` | Igual que el anterior, pasando el artefacto como argumento posicional. |

Ejemplos de nombre de subproceso para documentar/estandarizar comandos:

- `subproceso_respiratorio`
- `subproceso_actigrafia`

## Convenciones del repositorio

- Aislamiento por capa: `1_extract`, `2_transform` y `3_load` evolucionan de forma independiente, compartiendo `staging/` como area de handoff lineal.
- Logs centralizados: las tres capas escriben en `logs/` bajo la raíz de la instalación.
    - `1_extract`: `extract_<flow>_YYYY-MM-DD_HH-MM-SS.log`
    - `2_transform`: `transform_<flow>_YYYY-MM-DD_HH-MM-SS.log`
    - `3_load`: `load_<flow>_YYYY-MM-DD_HH-MM-SS.log`
- Contratos compartidos: `0_declarations/` define schemas reutilizables para evitar duplicación entre capas.
- Configuración declarativa: YAML por pipeline/flujo cuando aplica.
- Ejecución manual controlada en `load` para minimizar riesgo operativo en cargas.

## Requisitos generales

- Entorno virtual Python (`.venv`).
- `catdoc` para la extracción de DOC.
- Dependencias Python declaradas por capa y versiones comprobadas en `constraints.txt`.
- Credenciales GCP para `load` en:
    - `3_load/secrets/obsino_clisueno_key.json`

Desde la raíz del repositorio, con el entorno virtual activo, instalar las tres capas juntas:

```bash
python -m pip install \
    -c constraints.txt \
    -r 1_extract/requirements.txt \
    -r 2_transform/requirements.txt \
    -r 3_load/requirements.txt
python -m pip check
```

El 29/11/2026 el responsable aprobó WSL1 como entorno de producción para v6.0.0. La aprobación se limita a Windows Server 2019 Standard, build 17763, con WSL1, DrvFs/NTFS para originales y archivados, LXFS para repositorio, staging y estados, Python 3.12.3 y las 72 dependencias fijadas en `constraints.txt`. El operador confirmó 159/159 pruebas y un `pip check` satisfactorio en un entorno virtual limpio. Se fijan pandas 2.3.3 y PyArrow 23.0.1 para conservar el tipo Arrow exigido por el contrato Parquet. La decisión no autoriza el despliegue. Las pruebas acreditan compatibilidad funcional en el entorno ensayado. La durabilidad ante cortes eléctricos o fallos del sistema operativo queda fuera de su alcance. [Evidencia y preparación de E30](docs/pt07_validacion_despliegue.md#7-e30--procedimiento-de-despliegue-y-reversión-preparado).

### [v4.1.1] Corrección definitiva de rutas de salida y limpieza de depuración

- Los archivos de salida de `extract` (`extract_<flow>_<timestamp>.csv`) se generan siempre en la carpeta `staging/` bajo la raíz del proyecto, sin importar la configuración YAML ni el contexto de ejecución.
- Se elimina la posibilidad de rutas duplicadas o ambiguas.
- Se eliminan todos los mensajes de depuración en pantalla; el logging queda centralizado en archivos de log.
- Ver detalles en el CHANGELOG y en los README de cada capa.

## Ejecución de pruebas PSG

Las suites utilizan procesos separados porque existen módulos de prueba con el mismo nombre en distintas capas. Ejecutar una sola batería con estas cuatro invocaciones desde la raíz:

```bash
PYTHONPATH=1_extract .venv/bin/python -m unittest discover -s 1_extract/tests
PYTHONPATH=1_extract:2_transform .venv/bin/python -m unittest discover -s 2_transform/tests
PYTHONPATH=1_extract:2_transform .venv/bin/python -m unittest discover -s 3_load/tests
.venv/bin/python -m unittest discover -s scripts/tests
```

Incluyen las regresiones XPAP y la recuperación PSG, sin BigQuery real.

**Resultado histórico de referencia (24/11/2026):**
29 pruebas y 283 subpruebas superadas.

Estas pruebas utilizan datos sintéticos y clientes simulados; no realizan
cargas reales en BigQuery. Los resultados de la validación candidata se registran en PT07.
