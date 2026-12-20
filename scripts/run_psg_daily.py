"""Operación diaria PSG: lotes mensuales, seguimiento y recuperación conservadora."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from uuid import uuid4
from zoneinfo import ZoneInfo

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.psg_state import psg_lock, save, sync_dir
from scripts.psg_postgres_audit import report_safely
from scripts.psg_availability import refresh_safely

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / "staging"
LOGS = ROOT / "logs" / "psg_daily"
RUNNER = ROOT / "scripts" / "run_psg.py"
CONTRACT = ROOT / "0_declarations" / "psg.yaml"
BOGOTA = ZoneInfo("America/Bogota")
MONTHS = ("ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO",
          "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE")
RETRY_DELAYS = (300, 900, 1800)
MIN_AGE_SECONDS = 120
TERMINAL = {"OK", "WARNING", "EMPTY"}
RECOVERABLE_LOAD = {"READY", "SUBMITTED", "PENDING", "UNKNOWN", "CONFIRMED", "LOADED"}
COUNT_KEYS = {"extracted", "transformed", "received", "omitted", "sent", "inserted"}
ID_PATTERN = r"[0-9]{8}T[0-9]{6}_[0-9a-f]{32}"


class Blocked(RuntimeError):
    """Razón controlada, sin datos de pacientes."""
    def __init__(self, reason, run_id=None):
        super().__init__(reason)
        self.run_id = run_id


class Unavailable(Blocked):
    """Montaje o lote aparentemente activo; transitorio."""


def now():
    return datetime.now(timezone.utc).isoformat()


def new_id():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex


def months_for(day):
    previous_year, previous_month = (day.year - 1, 12) if day.month == 1 else (day.year, day.month - 1)
    return [(previous_year, previous_month), (day.year, day.month)]


def read_record(path):
    if not path.is_file() or path.is_symlink():
        raise Blocked("ESTADO_AUSENTE_O_NO_REGULAR")
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise Blocked("ESTADO_INVALIDO")
    return obj


class Journal:
    def __init__(self, directory, day, destination, requested_table_id=None):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.tick = time.monotonic()
        self.id = new_id()
        self.path = directory / f"{self.id}.json"
        self.data = {"id": self.id, "date_colombia": day.isoformat(),
                     "started_at": now(), "state": "STARTING", "destination": destination,
                     "events": [], "requested_table_id": requested_table_id}
        markers = sorted(p.name for p in ROOT.glob("v*") if re.fullmatch(r"v\d+\.\d+\.\d+", p.name))
        self.data["version"] = markers[0] if len(markers) == 1 else None
        try:
            revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                               stderr=subprocess.DEVNULL, text=True, timeout=5).strip()
            self.data["git_revision"] = revision if re.fullmatch(r"[0-9a-f]{40,64}", revision) else None
        except (OSError, subprocess.SubprocessError):
            self.data["git_revision"] = None
        self.event("INVOCATION_CREATED")

    def event(self, event_type, **fields):
        self.data["events"].append({"at": now(), "event": event_type, **fields})
        save(self.path, self.data)

    def finish(self, state, **fields):
        totals = Counter()
        for event in self.data["events"]:
            if event["event"] == "BATCH_FINISHED":
                totals.update(event["counts"])
        self.data.update(state=state, finished_at=now(), elapsed_s=time.monotonic() - self.tick,
                         counts=dict(totals), **fields)
        self.event("INVOCATION_FINISHED", state=state)


def history(directory):
    """Propiedad de ejecuciones y número de reanudaciones, persistido antes de invocar."""
    owned, finished = {}, set()
    retries = Counter()
    for path in sorted(directory.glob("*.json")):
        record = read_record(path)
        if record.get("id") != path.stem:
            raise Blocked("IDENTIDAD_DIARIA_INCONSISTENTE")
        for event in record["events"]:
            kind = event["event"]
            if kind not in {"BATCH_STARTED", "RESUME_STARTED", "BATCH_FINISHED", "BATCH_PRECHECK_FAILED"}:
                continue
            run_id = event["run_id"]
            if not isinstance(run_id, str) or not re.fullmatch(ID_PATTERN, run_id):
                raise Blocked("IDENTIDAD_LOTE_INVALIDA")
            if kind == "BATCH_STARTED":
                if run_id in owned:
                    raise Blocked("IDENTIDAD_LOTE_REPETIDA")
                owned[run_id] = (event["source"], record["destination"])
            elif kind == "RESUME_STARTED":
                retries[run_id] += 1
            else:
                finished.add(run_id)
    return owned, retries, finished


def roots_ready(source_root, archive, mount, staging):
    if not os.path.ismount(mount) or mount == Path("/"):
        raise Unavailable("MONTAJE_NO_DISPONIBLE")
    if not all(p.is_dir() for p in (source_root, archive, staging)):
        raise Blocked("DIRECTORIO_OPERATIVO_AUSENTE")
    if not all(os.access(p, os.R_OK | os.W_OK | os.X_OK) for p in (source_root, archive, staging)):
        raise Blocked("DIRECTORIO_OPERATIVO_INACCESIBLE")
    if not all(p.is_relative_to(mount) for p in (source_root, archive)):
        raise Blocked("RUTAS_FUERA_DEL_MONTAJE")
    if source_root.is_relative_to(archive) or archive.is_relative_to(source_root):
        raise Blocked("RUTAS_SOLAPADAS")
    if source_root.stat().st_dev != archive.stat().st_dev or staging.is_relative_to(mount):
        raise Blocked("DISPOSITIVOS_INCOMPATIBLES")


def check_stable(source):
    """No abrir documentos modificados recientemente; no garantiza exclusión del productor."""
    threshold = time.time() - MIN_AGE_SECONDS
    def onerror(error):
        raise error
    for directory, _, filenames in os.walk(source, onerror=onerror):
        for name in filenames:
            p = Path(directory) / name
            if p.suffix.lower() not in {".doc", ".rtf"}:
                continue
            try:
                if p.stat().st_mtime > threshold:
                    raise Unavailable("DOCUMENTOS_RECIENTES")
            except FileNotFoundError:
                raise Unavailable("INVENTARIO_CAMBIANTE") from None


def wait_ready(check, journal, **fields):
    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            check()
            return
        except Unavailable as error:
            if attempt == len(RETRY_DELAYS):
                raise Blocked(str(error)) from None
            delay = RETRY_DELAYS[attempt]
            journal.event("RETRY_WAIT", reason=str(error), delay_s=delay, **fields)
            time.sleep(delay)


def inert_precheck(record, staging):
    """Un ERROR antes de cualquier etapa y sin artefactos no pudo iniciar extracción."""
    run_id = record.get("id")
    if not isinstance(run_id, str) or not re.fullmatch(ID_PATTERN, run_id):
        return False
    return (record.get("state") == "ERROR" and record.get("stages") == {}
            and not record.get("recovery_blocked")
            and not any(staging.glob(f"extract_psg_{run_id}*"))
            and not any(p.name != "run.json" for p in (staging / "psg_runs" / run_id).iterdir()))


def mark_interrupted_invocations(journal):
    # Se invoca únicamente bajo exclusión: un hijo superviviente conservaría el bloqueo.
    for path in sorted(journal.path.parent.glob("*.json")):
        if path == journal.path:
            continue
        record = read_record(path)
        if record.get("id") != path.stem:
            raise Blocked("IDENTIDAD_DIARIA_INCONSISTENTE")
        if record.get("state") == "RUNNING":
            detected = now()
            record.update(state="INTERRUPTED", interruption_detected_at=detected)
            record["events"].append({"at": detected, "event": "INTERRUPTION_DETECTED",
                                     "detected_by": journal.id})
            save(path, record)
            journal.event("PREVIOUS_INVOCATION_INTERRUPTED", previous_id=path.stem)


def find_pending(staging, owned, destination):
    """No adoptar ejecuciones manuales ni dejar cargas antiguas pendientes."""
    runs = staging / "psg_runs"
    pending, terminal, inert = {}, {}, {}
    if runs.exists():
        for folder in sorted(runs.iterdir()):
            if not folder.is_dir() or folder.is_symlink():
                raise Blocked("DIRECTORIO_EJECUCION_INVALIDO")
            record = read_record(folder / "run.json")
            if record.get("id") != folder.name:
                raise Blocked("IDENTIDAD_EJECUCION_INCONSISTENTE")
            state = record.get("state")
            if state in TERMINAL:
                terminal[folder.name] = record
                continue
            if inert_precheck(record, staging):
                inert[folder.name] = record
                continue
            if state not in {"RUNNING", "ERROR"}:
                raise Blocked("ESTADO_EJECUCION_DESCONOCIDO")
            if folder.name not in owned or owned[folder.name][1] != destination:
                raise Blocked("EJECUCION_NO_AUTOMATICA_PENDIENTE", folder.name if re.fullmatch(ID_PATTERN, folder.name) else None)
            pending[folder.name] = record
    expected = {str(staging / f"extract_psg_{run_id}_transformed.load-state.json")
                for run_id in pending}
    for path in staging.glob("*.load-state.json"):
        state = read_record(path)
        if state["table"] != destination:
            continue
        if state["state"] != "LOADED" and str(path) not in expected:
            raise Blocked("CARGA_PENDIENTE_SIN_EJECUCION_AUTOMATICA")
    return pending, terminal, inert


def validate_resume(record, run_id, source, archive, mount, staging, destination):
    paths = record.get("paths", {})
    parquet = staging / f"extract_psg_{run_id}_transformed.parquet"
    load_path = parquet.with_suffix(".load-state.json")
    expected = {"source": str(source), "archive": str(archive), "mount": str(mount),
                "csv": str(staging / f"extract_psg_{run_id}.csv"),
                "parquet": str(parquet), "load_state": str(load_path)}
    if (record.get("id") != run_id or record.get("destination") != destination
            or any(paths.get(key) != value for key, value in expected.items())):
        raise Blocked("RUTAS_O_DESTINO_INCONSISTENTES")
    if record.get("recovery_blocked"):
        raise Blocked("EVIDENCIA_INCONSISTENTE")
    stages = record.get("stages", {})
    active = next((name for name in ("extract_audit", "transform", "load")
                   if name in stages and stages[name]["state"] != "OK"), None)
    if active == "load":
        state = read_record(load_path)
        if (state.get("table") != destination or state.get("source") != str(parquet)
                or state.get("state") not in RECOVERABLE_LOAD):
            raise Blocked("CARGA_NO_REINTENTABLE_AUTOMATICAMENTE")
        return "RECONCILIAR_CARGA"
    # Interrupción abrupta antes de terminar una etapa: solo con evidencia suficiente.
    if record.get("state") != "RUNNING" and (record.get("error") or {}).get("type") != "KeyboardInterrupt":
        raise Blocked("FALLO_NO_CLASIFICADO_COMO_TRANSITORIO", run_id)
    if active == "extract_audit":
        folder = staging / "psg_runs" / run_id
        if not (folder / "extract.checkpoint.json").is_file():
            raise Blocked("INVENTARIO_EXTRACCION_NO_CONFIRMADO")
        result = folder / "extract.json"
        if result.exists() and read_record(result).get("audit_state") == "ERROR":
            raise Blocked("AUDITORIA_BLOQUEANTE")
    return "REANUDAR_INTERRUPCION"


def batch_result(journal, record, run_id):
    counts = {k: v for k, v in record.get("counts", {}).items()
              if k in COUNT_KEYS and isinstance(v, int)}
    job_id = record.get("job_id")
    journal.event("BATCH_FINISHED", run_id=run_id, state=record["state"], counts=counts,
                  audit_state=record.get("audit", {}).get("state"),
                  job_id=job_id if isinstance(job_id, str) and re.fullmatch(r"psg_[0-9a-f]+", job_id) else None,
                  elapsed_s=record.get("elapsed_s") if isinstance(record.get("elapsed_s"), (int, float)) else None)
    return record["state"] == "WARNING" or record.get("audit", {}).get("state") == "ADVERTENCIA"


def run_batch(journal, run_id, source, archive, mount, staging, table_id, destination,
              descriptor, retries, resume=False):
    state_path = staging / "psg_runs" / run_id / "run.json"
    if not resume:
        journal.event("BATCH_STARTED", run_id=run_id, source=str(source))
    while True:
        if resume:
            journal.event("RECOVERY_CHECK", run_id=run_id)
            record = read_record(state_path)
            reason = validate_resume(record, run_id, source, archive, mount, staging, destination)
            attempt = retries[run_id]
            if attempt >= len(RETRY_DELAYS):
                raise Blocked("REINTENTOS_AGOTADOS", run_id)
            delay = RETRY_DELAYS[attempt]
            journal.event("RETRY_WAIT", run_id=run_id, reason=reason, delay_s=delay)
            time.sleep(delay)
            journal.event("RESUME_STARTED", run_id=run_id, attempt=attempt + 1)
            retries[run_id] += 1
            args = ["--resume", run_id]
        else:
            args = ["--input", str(source), "--archive-dest", str(archive),
                    "--mount", str(mount), "--table-id", table_id, "--execution-id", run_id]
        console = journal.path.with_suffix(".console.log")
        fd = os.open(console, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
        with os.fdopen(fd, "ab") as log:
            result = subprocess.run([sys.executable, str(RUNNER), *args], cwd=ROOT,
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                    pass_fds=(descriptor,),
                                    env={**os.environ, "PSG_LOCK_FD": str(descriptor)}, check=False)
        record = read_record(state_path)
        if record.get("id") != run_id:
            raise Blocked("IDENTIDAD_EJECUCION_INCONSISTENTE")
        if result.returncode == 0 and record.get("state") in TERMINAL:
            return batch_result(journal, record, run_id)
        journal.event("BATCH_ATTEMPT_FAILED", run_id=run_id,
                      returncode=result.returncode, state=record.get("state"),
                      error_type=(record.get("error") or {}).get("type"))
        if inert_precheck(record, staging):
            journal.event("BATCH_PRECHECK_FAILED", run_id=run_id)
            raise Blocked("PRECHECK_FALLIDO_SIN_EXTRACCION", run_id)
        if record.get("state") not in {"RUNNING", "ERROR"}:
            raise Blocked("RESULTADO_EJECUCION_INCONSISTENTE")
        resume = True


def daily(source_root, archive, mount, table_id, *, day=None, staging=None, logs=None):
    day = day or datetime.now(BOGOTA).date()
    journal = Journal(Path(logs or LOGS), day, None, requested_table_id=table_id)
    try:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table_id) or table_id.lower() == "tbl_psg_legacy_prd":
            raise Blocked("TABLA_CANONICA_INVALIDA")
        config = yaml.safe_load(CONTRACT.read_text())["load"]
        destination = f"{config['project_id']}.{config['dataset_id']}.{table_id}"
        journal.data["destination"] = destination
        journal.event("CONFIGURATION_LOADED")
        root, archive, mount = (Path(p).resolve() for p in (source_root, archive, mount))
        staging = Path(staging or STAGING).resolve(strict=True)
        # El mismo bloqueo que usan las CLI; los hijos heredan el descriptor.
        try:
            with psg_lock(staging, blocking=False) as descriptor:
                journal.data["state"] = "RUNNING"
                journal.event("LOCK_ACQUIRED")
                mark_interrupted_invocations(journal)
                wait_ready(lambda: roots_ready(root, archive, mount, staging), journal)
                credential = ROOT / config["service_account_json"]
                if not credential.is_file() or not os.access(credential, os.R_OK):
                    raise Blocked("CREDENCIAL_NO_DISPONIBLE")
                owned, retries, finished = history(journal.path.parent)
                pending, terminal, inert = find_pending(staging, owned, destination)
                for run_id in inert:
                    if run_id in owned and owned[run_id][1] == destination and run_id not in finished:
                        journal.event("BATCH_PRECHECK_FAILED", run_id=run_id)
                for run_id, (_, table) in owned.items():
                    if table == destination and run_id not in finished and run_id not in pending and run_id not in terminal and run_id not in inert:
                        raise Blocked("MANIFIESTO_DE_LOTE_NO_LOCALIZADO", run_id)
                warning = False
                # Reconciliar registros terminales cuyo padre desapareció antes de registrarlos.
                for run_id, record in terminal.items():
                    if run_id in owned and owned[run_id][1] == destination and run_id not in finished:
                        if record.get("destination") != destination or record.get("paths", {}).get("source") != owned[run_id][0]:
                            raise Blocked("RESULTADO_PREVIO_INCONSISTENTE", run_id)
                        warning |= batch_result(journal, record, run_id)
                for run_id, record in pending.items():
                    source = Path(owned[run_id][0])
                    if not source.is_relative_to(root) or source.resolve() != source:
                        raise Blocked("ORIGEN_PENDIENTE_FUERA_DE_RAIZ")
                    warning |= run_batch(journal, run_id, source, archive, mount, staging,
                                         table_id, destination, descriptor, retries, resume=True)
                for year, month in months_for(day):
                    source = root / str(year) / MONTHS[month - 1]
                    if not source.exists():
                        journal.event("PERIOD_ABSENT", period=f"{year}-{month:02d}")
                        warning = True
                        continue
                    if source.resolve() != source or not source.is_dir():
                        raise Blocked("PERIODO_NO_REGULAR")
                    wait_ready(lambda: check_stable(source), journal, period=f"{year}-{month:02d}")
                    warning |= run_batch(journal, new_id(), source, archive, mount, staging,
                                         table_id, destination, descriptor, retries)
                states = [e["state"] for e in journal.data["events"] if e["event"] == "BATCH_FINISHED"]
                state = "WARNING" if warning else ("EMPTY" if not states or all(s == "EMPTY" for s in states) else "OK")
                journal.finish(state)
        except RuntimeError as error:
            if str(error) == "Ya hay un proceso PSG activo" and journal.data["state"] == "STARTING":
                journal.finish("SKIPPED_LOCKED")
            else:
                raise
    except Blocked as error:
        journal.finish("BLOCKED", reason=str(error), blocked_run_id=error.run_id)
    except BaseException as error:
        journal.finish("ERROR", error_type=type(error).__name__)
        if not isinstance(error, (Exception, KeyboardInterrupt)):
            raise
    return journal.path


def main():
    parser = argparse.ArgumentParser(description="Operación diaria PSG: mes anterior y actual")
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--archive-dest", required=True, type=Path)
    parser.add_argument("--mount", required=True, type=Path)
    parser.add_argument("--table-id", required=True)
    args = parser.parse_args()
    try:
        path = daily(args.input_root, args.archive_dest, args.mount, args.table_id)
        record = read_record(path)
        state = record["state"]
        print(f"PSG DAILY {state}: {path}", flush=True)
        report_safely(root=ROOT, logs=path.parent, requested_table_id=args.table_id,
                      invocation_id=path.stem)
        if state in TERMINAL:
            refresh_safely(root=ROOT, logs=path.parent, destination=record.get("destination"),
                           invocation_id=path.stem)
        return 0 if state in TERMINAL | {"SKIPPED_LOCKED"} else 1
    except (Exception, KeyboardInterrupt) as error:
        print(f"PSG DAILY ERROR: {type(error).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
