"""Fotografía diaria de disponibilidad PSG, independiente de audit.load_control."""
from __future__ import annotations

from contextlib import closing
from datetime import date, datetime, timedelta, timezone
import fcntl
from pathlib import Path
import sys
from uuid import uuid4
from zoneinfo import ZoneInfo

import yaml

from scripts.psg_postgres_audit import CONFIG, ROOT, LOGS, Config, connect, count, now
from scripts.psg_state import save

# Una sola tabla de disponibilidad en PostgreSQL: nunca poblarla con datos DEV.
DESTINATION = "observatorio-ino-1.clisueno.tbl_psg_prd"
BOGOTA = ZoneInfo("America/Bogota")
QUERY = """
WITH dias AS (
    SELECT fecha_estudio
    FROM UNNEST(GENERATE_DATE_ARRAY(
        DATE_SUB(CURRENT_DATE('America/Bogota'), INTERVAL 30 DAY),
        DATE_SUB(CURRENT_DATE('America/Bogota'), INTERVAL 1 DAY)
    )) AS fecha_estudio
), psg AS (
    SELECT meta_fecha_estudio AS fecha_estudio, COUNT(*) AS registros_disponibles
    FROM `observatorio-ino-1.clisueno.tbl_psg_prd`
    WHERE meta_fecha_estudio BETWEEN
        DATE_SUB(CURRENT_DATE('America/Bogota'), INTERVAL 30 DAY)
        AND DATE_SUB(CURRENT_DATE('America/Bogota'), INTERVAL 1 DAY)
    GROUP BY fecha_estudio
)
SELECT d.fecha_estudio, COALESCE(p.registros_disponibles, 0) AS registros_disponibles,
       CURRENT_TIMESTAMP() AS consultado_en
FROM dias d
LEFT JOIN psg p USING (fecha_estudio)
ORDER BY d.fecha_estudio
"""
UPSERT = """
INSERT INTO audit.psg_daily_availability AS actual
    (fecha_estudio, registros_disponibles, consultado_en)
VALUES (%s, %s, %s)
ON CONFLICT (fecha_estudio) DO UPDATE SET
    registros_disponibles = EXCLUDED.registros_disponibles,
    consultado_en = EXCLUDED.consultado_en
WHERE actual.consultado_en < EXCLUDED.consultado_en
"""


def validate_snapshot(rows):
    results = []
    for row in rows:
        day, n, queried = (row["fecha_estudio"], row["registros_disponibles"],
                           row["consultado_en"])
        if type(day) is not date or not isinstance(queried, datetime) or queried.utcoffset() is None:
            raise ValueError("FECHA_INVALIDA")
        results.append((day, count(n), queried.astimezone(timezone.utc)))
    if len(results) != 30 or len({r[2] for r in results}) != 1:
        raise ValueError("FOTOGRAFIA_INCOMPLETA")
    results.sort()
    today = results[0][2].astimezone(BOGOTA).date()
    if [r[0] for r in results] != [today - timedelta(days=i) for i in range(30, 0, -1)]:
        raise ValueError("VENTANA_INVALIDA")
    return results


def query_bigquery(root):
    contract = yaml.safe_load((Path(root) / "0_declarations/psg.yaml").read_text())["load"]
    if (f"{contract['project_id']}.{contract['dataset_id']}" != DESTINATION.rsplit(".", 1)[0]
            or contract["date_field"] != "meta_fecha_estudio"):
        raise ValueError("CONTRATO_INCOMPATIBLE")
    credential = Path(root) / contract["service_account_json"]
    # Importación perezosa: con la opción deshabilitada no hay consulta ni autenticación.
    from google.cloud import bigquery

    with closing(bigquery.Client.from_service_account_json(
        str(credential), project=contract["project_id"]
    )) as client:
        job = client.query(QUERY, job_config=bigquery.QueryJobConfig(use_query_cache=False),
                           timeout=30)
        return validate_snapshot(job.result(timeout=120))


def write_snapshot(conn, rows):
    """Una transacción, sin DELETE; una consulta anterior nunca sustituye a otra posterior."""
    queried = rows[0][2]
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT MAX(consultado_en) FROM audit.psg_daily_availability")
        latest = cur.fetchone()[0]
        if latest is not None and latest > queried:
            return False
        cur.executemany(UPSERT, rows)
        cur.execute("""
            SELECT fecha_estudio, registros_disponibles, consultado_en
            FROM audit.psg_daily_availability
            WHERE consultado_en = %s
            ORDER BY fecha_estudio
        """, (queried,))
        if cur.fetchall() != rows:
            raise ValueError("CONCILIACION_FALLIDA")
    return True


def refresh(root, logs, *, destination=DESTINATION, invocation_id=None):
    root, logs = Path(root), Path(logs)
    config_path = root / CONFIG.name
    if not config_path.exists():
        return {"state": "DISABLED"}
    config = Config.load(config_path)
    if not config.availability_enabled:
        return {"state": "DISABLED"}
    if destination != DESTINATION or config.destination != DESTINATION:
        return {"state": "DISABLED_FOR_DESTINATION"}

    # Compartir exclusión de túnel con report_pending, no el bloqueo del ETL.
    audit_dir = logs / "postgres_audit"
    directory = audit_dir / "availability"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = directory / f"{uuid4().hex}.json"
    report = {"at": now(), "invocation_id": invocation_id}
    try:
        with (audit_dir / ".audit.lock").open("a", encoding="utf-8") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                report["state"] = "BUSY"
                return report
            rows = query_bigquery(root)
            with connect(config) as conn:
                written = write_snapshot(conn, rows)
            report.update(state="OK" if written else "STALE",
                          days=len(rows), records=sum(r[1] for r in rows),
                          consulted_at=rows[0][2].isoformat())
    except (Exception, KeyboardInterrupt) as error:
        report.update(state="PENDING", error_type=type(error).__name__)
    finally:
        if "state" in report:
            report["finished_at"] = now()
            save(path, report)
    return report


def refresh_safely(*, root=ROOT, logs=LOGS, destination=DESTINATION, invocation_id=None):
    """Nunca modificar el journal original ni el resultado de la carga o de la auditoría."""
    try:
        result = refresh(root, logs, destination=destination, invocation_id=invocation_id)
        state = result["state"]
        if not state.startswith("DISABLED"):
            print(f"PSG AVAILABILITY {state}: dias={result.get('days', 0)}; "
                  f"registros={result.get('records', 0)}; error={result.get('error_type', '')}",
                  file=sys.stderr, flush=True)
        return state
    except (Exception, KeyboardInterrupt) as error:
        try:
            print(f"PSG AVAILABILITY PENDING: {type(error).__name__}", file=sys.stderr, flush=True)
        except OSError:
            pass
        return "PENDING"


def main():
    # Consulta y replica solo disponibilidad, sin extracción ni carga clínica.
    return 0 if refresh_safely() == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
