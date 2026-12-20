"""Réplica de metadatos PSG finalizados hacia audit.load_control (opt-in local)."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

from scripts.psg_state import save

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / ".env.psg-audit.json"
LOGS = ROOT / "logs" / "psg_daily"
LOCAL_PORT = 15432
ID_PATTERN = r"[0-9]{8}T[0-9]{6}_[0-9a-f]{32}"
STATUS = {"OK": "success", "EMPTY": "success", "WARNING": "warning",
          "SKIPPED_LOCKED": "skipped_locked", "ERROR": "failed",
          "BLOCKED": "failed", "INTERRUPTED": "failed"}


class AuditConflict(RuntimeError):
    """El identificador existe con evidencia diferente; no reemplazar."""


@dataclass(frozen=True)
class Config:
    destination: str
    ssh_host: str
    ssh_user: str
    ssh_key: str
    known_hosts: str
    pg_database: str
    pg_user: str
    pg_passfile: str
    availability_enabled: bool = False

    @property
    def target(self):
        return tuple(self.destination.split(".")[1:])

    @classmethod
    def load(cls, path):
        config = cls(**json.loads(Path(path).read_text(encoding="utf-8")))
        if (type(config.availability_enabled) is not bool
                or not all(isinstance(v, str) and v for k, v in vars(config).items()
                           if k != "availability_enabled")):
            raise ValueError("CONFIGURACION_INVALIDA")
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*",
                            config.destination):
            raise ValueError("DESTINO_INVALIDO")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", config.ssh_host) or not re.fullmatch(
                r"[A-Za-z_][A-Za-z0-9_-]*", config.ssh_user):
            raise ValueError("SSH_CONFIG_INVALIDA")
        return config


def now():
    return datetime.now(timezone.utc).isoformat()


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("TIMESTAMP_SIN_ZONA")
    return dt


def count(value):
    if type(value) is not int or not 0 <= value <= 2**63 - 1:
        raise ValueError("RECUENTO_INVALIDO")
    return value


def row_from_journal(path, config):
    """La evidencia exacta son los bytes leídos; los journals activos no se envían."""
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("BITACORA_NO_REGULAR")
    raw = path.read_bytes()
    record = json.loads(raw)
    if record.get("id") != path.stem or not re.fullmatch(ID_PATTERN, path.stem):
        raise ValueError("IDENTIDAD_INVALIDA")
    state = record["state"]
    if state in {"STARTING", "RUNNING"}:
        return None
    if state not in STATUS:
        raise ValueError("ESTADO_INVALIDO")
    schema, table = config.target
    if record.get("destination") != config.destination:
        # En errores previos a cargar YAML, solo atribuir el destino si fue solicitado.
        if not (record.get("destination") is None and record.get("requested_table_id") == table
                and state in {"ERROR", "BLOCKED"}):
            return None
    started = timestamp(record["started_at"])
    finished = None
    if state == "INTERRUPTED":
        # La detección posterior no equivale a la hora de finalización.
        totals = {"extracted": 0, "inserted": 0}
        for event in record["events"]:
            if event["event"] == "BATCH_FINISHED":
                for key in totals:
                    totals[key] += count(event["counts"].get(key, 0))
    else:
        finished = timestamp(record["finished_at"])
        totals = record["counts"]
    error = None
    if STATUS[state] == "failed":
        error = state
        code = record.get("reason") if state == "BLOCKED" else record.get("error_type")
        if isinstance(code, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}", code):
            error += ":" + code
    return {
        "load_id": path.stem, "pipeline_name": "clisueno_psg_daily",
        "target_schema": schema, "target_table": table, "source_system": "PSG",
        "source_file": f"logs/psg_daily/{path.name}",
        "source_file_hash": hashlib.sha256(raw).hexdigest(),
        "rows_read": count(totals.get("extracted", 0)),
        "rows_loaded": count(totals.get("inserted", 0)),
        "started_at": started, "finished_at": finished,
        "status": STATUS[state], "error_message": error,
    }


INSERT = """
    INSERT INTO audit.load_control (
        load_id, pipeline_name, target_schema, target_table, source_system,
        source_file, source_file_hash, rows_read, rows_loaded,
        started_at, finished_at, status, error_message
    ) VALUES (
        %(load_id)s, %(pipeline_name)s, %(target_schema)s, %(target_table)s,
        %(source_system)s, %(source_file)s, %(source_file_hash)s,
        %(rows_read)s, %(rows_loaded)s, %(started_at)s, %(finished_at)s,
        %(status)s, %(error_message)s
    )
    ON CONFLICT (load_id) DO NOTHING
"""


def send_row(conn, row):
    # No UPDATE: un conflicto de hash exige revisión, incluso tras commit incierto.
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(INSERT, row)
        cur.execute("SELECT source_file_hash FROM audit.load_control WHERE load_id = %s",
                    (row["load_id"],))
        if cur.fetchone() != (row["source_file_hash"],):
            raise AuditConflict()


@contextmanager
def tunnel(config):
    """Un maestro SSH en primer plano; el socket de control confirma que sigue activo."""
    with tempfile.TemporaryDirectory(prefix="psg-audit-") as directory:
        control = Path(directory) / "socket"
        target = f"{config.ssh_user}@{config.ssh_host}"
        common = ["ssh", "-F", "/dev/null", "-S", str(control)]
        command = common + [
            "-M", "-N", "-T",
            "-i", str(Path(config.ssh_key).expanduser()),
            "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
            "-o", "PreferredAuthentications=publickey",
            "-o", "StrictHostKeyChecking=yes", "-o", "HostKeyAlgorithms=ssh-ed25519",
            "-o", "GlobalKnownHostsFile=/dev/null",
            "-o", "UserKnownHostsFile=" + str(Path(config.known_hosts).expanduser()),
            "-o", "UpdateHostKeys=no", "-o", "ExitOnForwardFailure=yes",
            "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=5",
            "-o", "ServerAliveCountMax=2", "-o", "ControlPersist=no",
            "-L", f"127.0.0.1:{LOCAL_PORT}:127.0.0.1:5432", target,
        ]
        with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as proc:
            try:
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    if proc.poll() is not None:
                        raise RuntimeError("TUNEL_NO_DISPONIBLE")
                    if control.exists():
                        ready = subprocess.run(common + ["-O", "check", target],
                                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                               stderr=subprocess.DEVNULL, timeout=2, check=False)
                        if ready.returncode == 0 and proc.poll() is None:
                            break
                    time.sleep(0.1)
                else:
                    raise TimeoutError("TUNEL_NO_DISPONIBLE")
                yield
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()


@contextmanager
def connect(config):
    passfile = Path(config.pg_passfile).expanduser()
    info = passfile.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600):
        raise PermissionError("PASSFILE_INSEGURO")
    if os.environ.get("PGPASSWORD"):
        raise ValueError("PGPASSWORD_NO_PERMITIDO")
    # Importar únicamente cuando la réplica opcional tenga registros pendientes.
    import psycopg

    with tunnel(config):
        with psycopg.connect(host="127.0.0.1", hostaddr="127.0.0.1", port=LOCAL_PORT,
                             dbname=config.pg_database,
                             user=config.pg_user, passfile=str(passfile),
                             connect_timeout=5, options="-c statement_timeout=5000 -c lock_timeout=5000",
                             application_name="obsino_psg_audit", autocommit=True) as conn:
            yield conn


def report_pending(config_path, logs, *, requested_table_id=None, invocation_id=None):
    """Procesa pendientes sin cambiar journals PSG ni disparar cargas BigQuery."""
    config_path, logs = Path(config_path), Path(logs)
    if not config_path.exists():
        return {"state": "DISABLED"}
    directory = logs / "postgres_audit"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    attempts = directory / "attempts"
    receipts = directory / "receipts"
    for folder in (attempts, receipts):
        folder.mkdir(exist_ok=True, mode=0o700)
    report = {"at": now(), "invocation_id": invocation_id,
              "reported": 0, "already_reported": 0, "queued": 0, "failed": []}
    attempt_path = attempts / f"{uuid4().hex}.json"
    try:
        config = Config.load(config_path)
        if requested_table_id is not None and requested_table_id != config.target[1]:
            return {"state": "DISABLED_FOR_DESTINATION"}
        with (directory / ".audit.lock").open("a", encoding="utf-8") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                report["state"] = "BUSY"
                return report
            pending = []
            for path in sorted(logs.glob("*.json")):
                try:
                    row = row_from_journal(path, config)
                    if row is None:
                        continue
                    receipt = receipts / path.name
                    if receipt.exists():
                        existing = json.loads(receipt.read_text(encoding="utf-8"))
                        if (existing.get("load_id") != row["load_id"]
                                or existing.get("source_file_hash") != row["source_file_hash"]):
                            raise AuditConflict()
                        report["already_reported"] += 1
                    else:
                        pending.append((row, receipt))
                except Exception as error:
                    report["failed"].append({"load_id": path.stem, "error_type": type(error).__name__})
            report["queued"] = len(pending)
            if pending:
                try:
                    with connect(config) as conn:
                        for row, receipt in pending:
                            try:
                                send_row(conn, row)
                                # Después de confirmar PostgreSQL, nunca antes.
                                save(receipt, {"load_id": row["load_id"],
                                               "source_file_hash": row["source_file_hash"],
                                               "reported_at": now()})
                                report["reported"] += 1
                            except Exception as error:
                                report["failed"].append({"load_id": row["load_id"],
                                                         "error_type": type(error).__name__})
                except Exception as error:
                    report["failed"].append({"error_type": type(error).__name__})
            report["state"] = "PENDING" if report["failed"] else "OK"
    except Exception as error:
        report["state"] = "PENDING"
        report["failed"].append({"error_type": type(error).__name__})
    finally:
        if "state" in report:
            report["finished_at"] = now()
            save(attempt_path, report)
    return report


def report_safely(*, root=ROOT, logs=LOGS, requested_table_id=None, invocation_id=None):
    """Nunca cambiar el código de salida ni el estado del ETL por la réplica."""
    try:
        result = report_pending(Path(root) / CONFIG.name, logs,
                                requested_table_id=requested_table_id, invocation_id=invocation_id)
        if not result["state"].startswith("DISABLED"):
            print(f"PSG AUDIT {result['state']}: SQL={result.get('reported', 0)}; "
                  f"errores={len(result.get('failed', []))}", file=sys.stderr, flush=True)
        return result["state"]
    except (Exception, KeyboardInterrupt) as error:
        try:
            print(f"PSG AUDIT PENDING: {type(error).__name__}", file=sys.stderr, flush=True)
        except OSError:
            pass
        return "PENDING"


def main():
    # Reintento explícito de auditoría: no ejecuta el supervisor ni toca BigQuery.
    return 0 if report_safely() == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
