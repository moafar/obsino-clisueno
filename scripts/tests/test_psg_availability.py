"""Pruebas de fotografías de disponibilidad, sin BigQuery ni PostgreSQL real."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timedelta, timezone
import fcntl
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import psg_availability as availability
from scripts import psg_postgres_audit as audit
from scripts import run_psg_daily as daily


class AvailabilityTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.logs = self.root / "logs"
        self.path = self.root / audit.CONFIG.name
        self.config = audit.Config(
            destination=availability.DESTINATION, ssh_host="example.invalid",
            ssh_user="audit_user", ssh_key="/fake/key", known_hosts="/fake/known_hosts",
            pg_database="test", pg_user="audit_user", pg_passfile="/fake/passfile",
            availability_enabled=True,
        )
        self.path.write_text(json.dumps(vars(self.config)))
        # A las 02:00 UTC aún es el día anterior en Colombia.
        self.queried = datetime(2026, 12, 21, 2, tzinfo=timezone.utc)
        self.raw = [{"fecha_estudio": date(2026, 11, 20) + timedelta(days=i),
                     "registros_disponibles": i, "consultado_en": self.queried}
                    for i in range(30)]
        self.rows = availability.validate_snapshot(self.raw)

    def test_window_bogota_and_zeros(self):
        rows = availability.validate_snapshot(reversed(self.raw))
        self.assertEqual(self.rows, rows)
        self.assertEqual((date(2026, 11, 20), 0), rows[0][:2])
        self.assertEqual((date(2026, 12, 19), 29), rows[-1][:2])

    def test_reject_incomplete_duplicate_bad_timestamp_and_invalid_counts(self):
        cases = [self.raw[:-1], [self.raw[0]] + self.raw[:-1]]
        for key, value in [("registros_disponibles", -1), ("registros_disponibles", True),
                           ("fecha_estudio", date(2026, 11, 19)),
                           ("consultado_en", self.queried.replace(tzinfo=None)),
                           ("consultado_en", self.queried + timedelta(seconds=1))]:
            cases.append([dict(self.raw[0], **{key: value})] + self.raw[1:])
        for rows in cases:
            with self.subTest(rows=len(rows)), self.assertRaises(ValueError):
                availability.validate_snapshot(rows)

    def test_config_compatibility_and_invalid_boolean(self):
        values = vars(self.config).copy()
        values.pop("availability_enabled")
        self.path.write_text(json.dumps(values))
        self.assertFalse(audit.Config.load(self.path).availability_enabled)
        values["availability_enabled"] = "true"
        self.path.write_text(json.dumps(values))
        with self.assertRaises(ValueError):
            audit.Config.load(self.path)

    def test_disabled_no_queries(self):
        with patch.object(availability, "query_bigquery") as query, patch.object(
                availability, "connect") as connect:
            self.path.unlink()
            self.assertEqual("DISABLED", availability.refresh(self.root, self.logs)["state"])
            self.path.write_text(json.dumps(vars(self.config) | {"availability_enabled": False}))
            self.assertEqual("DISABLED", availability.refresh(self.root, self.logs)["state"])
            self.path.write_text(json.dumps(vars(self.config)))
            self.assertEqual("DISABLED_FOR_DESTINATION", availability.refresh(
                self.root, self.logs, destination="synthetic.test.psg")["state"])
            self.path.write_text(json.dumps(vars(self.config) | {"destination": "synthetic.test.psg"}))
            self.assertEqual("DISABLED_FOR_DESTINATION", availability.refresh(self.root, self.logs)["state"])
        query.assert_not_called()
        connect.assert_not_called()
        self.assertFalse(self.logs.exists())

    def test_query_uses_contract_credential_and_no_cache(self):
        decl = self.root / "0_declarations"
        decl.mkdir()
        (decl / "psg.yaml").write_text(
            "load:\n  project_id: observatorio-ino-1\n  dataset_id: clisueno\n"
            "  date_field: meta_fecha_estudio\n  service_account_json: fake/key.json\n")
        bq = MagicMock()
        client = bq.Client.from_service_account_json.return_value
        client.query.return_value.result.return_value = self.raw
        with patch.dict(sys.modules, {"google": MagicMock(), "google.cloud": MagicMock(bigquery=bq),
                                      "google.cloud.bigquery": bq}):
            self.assertEqual(self.rows, availability.query_bigquery(self.root))
        bq.Client.from_service_account_json.assert_called_once_with(
            str(self.root / "fake/key.json"), project="observatorio-ino-1")
        bq.QueryJobConfig.assert_called_once_with(use_query_cache=False)
        self.assertIn(availability.DESTINATION, client.query.call_args.args[0])
        self.assertIn("INTERVAL 30 DAY", client.query.call_args.args[0])
        client.query.return_value.result.assert_called_once_with(timeout=120)
        client.close.assert_called_once()

    def conn(self, latest=None):
        conn = MagicMock()
        cur = conn.cursor.return_value.__enter__.return_value
        cur.fetchone.return_value = (latest,)
        cur.fetchall.return_value = self.rows
        return conn, cur

    def test_atomic_upsert_and_reconciliation(self):
        conn, cur = self.conn()
        self.assertTrue(availability.write_snapshot(conn, self.rows))
        cur.executemany.assert_called_once_with(availability.UPSERT, self.rows)
        self.assertIn("actual.consultado_en < EXCLUDED.consultado_en", availability.UPSERT)
        self.assertEqual((self.queried,), cur.execute.call_args.args[1])
        conn.transaction.return_value.__exit__.assert_called_once_with(None, None, None)

    def test_replay_same_timestamp_reconciles(self):
        conn, cur = self.conn(self.queried)
        self.assertTrue(availability.write_snapshot(conn, self.rows))
        cur.executemany.assert_called_once()
        conn.transaction.return_value.__exit__.assert_called_once_with(None, None, None)

    def test_stale_snapshot_does_not_write(self):
        conn, cur = self.conn(self.queried + timedelta(seconds=1))
        self.assertFalse(availability.write_snapshot(conn, self.rows))
        cur.executemany.assert_not_called()

    def test_incomplete_db_rows_abort_transaction(self):
        conn, cur = self.conn()
        cur.fetchall.return_value = self.rows[:-1]
        with self.assertRaises(ValueError):
            availability.write_snapshot(conn, self.rows)
        self.assertIs(ValueError, conn.transaction.return_value.__exit__.call_args.args[0])

    def test_sql_failure_aborts_transaction(self):
        conn, cur = self.conn()
        cur.executemany.side_effect = RuntimeError("sensitive")
        with self.assertRaises(RuntimeError):
            availability.write_snapshot(conn, self.rows)
        self.assertIs(RuntimeError, conn.transaction.return_value.__exit__.call_args.args[0])

    def test_shared_audit_lock_skips_refresh(self):
        directory = self.logs / "postgres_audit"
        directory.mkdir(parents=True)
        with (directory / ".audit.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with patch.object(availability, "query_bigquery") as query:
                self.assertEqual("BUSY", availability.refresh(self.root, self.logs)["state"])
            query.assert_not_called()

    def test_query_failure_keeps_last_snapshot_and_no_connection(self):
        with patch.object(availability, "query_bigquery", side_effect=OSError("secret")), patch.object(
                availability, "connect") as connect:
            report = availability.refresh(self.root, self.logs)
        connect.assert_not_called()
        self.assertEqual("PENDING", report["state"])
        self.assertNotIn("secret", json.dumps(report))
        self.assertEqual(1, len(list((self.logs / "postgres_audit/availability").glob("*.json"))))

    def test_ok_refresh_reports_aggregate_only(self):
        conn, _ = self.conn()
        with patch.object(availability, "query_bigquery", return_value=self.rows), patch.object(
                availability, "connect") as connect:
            connect.return_value.__enter__.return_value = conn
            report = availability.refresh(self.root, self.logs, invocation_id="synthetic")
        self.assertEqual(("OK", 30, 435), (report["state"], report["days"], report["records"]))
        self.assertEqual(self.queried.isoformat(), report["consulted_at"])
        self.assertNotIn("fecha_estudio", json.dumps(report))

    def test_daily_only_terminal_normal_states_and_failure_isolated(self):
        args = ["run_psg_daily.py", "--input-root", "/synthetic", "--archive-dest", "/archive",
                "--mount", "/mount", "--table-id", "tbl_psg_prd"]
        path = self.root / "journal.json"
        for state in ("OK", "EMPTY", "WARNING", "ERROR", "BLOCKED", "SKIPPED_LOCKED"):
            with self.subTest(state=state):
                path.write_text(json.dumps({"state": state, "destination": availability.DESTINATION}))
                with patch.object(sys, "argv", args), patch.object(daily, "ROOT", self.root), patch.object(
                        daily, "daily", return_value=path), patch.object(daily, "report_safely") as report, patch.object(
                        availability, "refresh", side_effect=RuntimeError("secret")) as refresh, redirect_stdout(
                        io.StringIO()), redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(int(state in ("ERROR", "BLOCKED")), daily.main())
                report.assert_called_once()
                self.assertEqual(int(state in daily.TERMINAL), refresh.call_count)
                self.assertNotIn("secret", err.getvalue())
                self.assertEqual(state, json.loads(path.read_text())["state"])


if __name__ == "__main__":
    unittest.main()
