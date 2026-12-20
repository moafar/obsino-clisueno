"""Pruebas sintéticas de réplica; no abren túneles ni conexiones reales."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import hashlib
import fcntl
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import psg_postgres_audit as audit
from scripts import run_psg_daily as daily


class PgAuditTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.logs = self.root / "logs"
        self.logs.mkdir()
        self.config_path = self.root / audit.CONFIG.name
        self.config = audit.Config(destination="synthetic.test.psg", ssh_host="example.invalid",
                                   ssh_user="audit_user", ssh_key="/fake/key",
                                   known_hosts="/fake/known_hosts", pg_database="test",
                                   pg_user="audit_user", pg_passfile=str(self.root / "passfile"))
        self.config_path.write_text(json.dumps(vars(self.config)), encoding="utf-8")
        self.calls = []
        self.next_id = 0
        self.journal_base = {
            "destination": self.config.destination, "requested_table_id": "psg",
            "state": "OK", "started_at": "2026-12-20T08:00:00+00:00",
            "finished_at": "2026-12-20T08:00:12+00:00",
            "events": [], "counts": {"extracted": 3, "inserted": 2, "omitted": 1},
        }

    def journal(self, **updates):
        self.next_id += 1
        id = "20261220T080000_" + f"{self.next_id:032x}"
        path = self.logs / f"{id}.json"
        path.write_text(json.dumps(dict(self.journal_base, id=id) | updates), encoding="utf-8")
        return path

    @contextmanager
    def fake_connect(self, config):
        self.assertEqual(config, self.config)
        yield object()

    def fake_send(self, conn, row):
        self.calls.append(row)

    def report(self):
        return audit.report_pending(self.config_path, self.logs)

    def receipt(self, path):
        return self.logs / "postgres_audit" / "receipts" / path.name

    def test_mapping_all_final_states(self):
        for state, expected in audit.STATUS.items():
            with self.subTest(state=state):
                path = self.journal(state=state)
                row = audit.row_from_journal(path, self.config)
                self.assertEqual(expected, row["status"])
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), row["source_file_hash"])
                self.assertEqual(path.stem, row["load_id"])
                self.assertEqual(("test", "psg"), (row["target_schema"], row["target_table"]))
                self.assertEqual("clisueno_psg_daily", row["pipeline_name"])
                self.assertEqual("PSG", row["source_system"])
                self.assertEqual("logs/psg_daily/" + path.name, row["source_file"])
                self.assertNotIn("source_start_date", row)
                self.assertEqual(timezone.utc, row["started_at"].tzinfo)
                if state != "INTERRUPTED":
                    self.assertEqual((3, 2), (row["rows_read"], row["rows_loaded"]))
                    self.assertEqual(datetime(2026, 12, 20, 8, 0, 12, tzinfo=timezone.utc), row["finished_at"])

    def test_interruption_counts_only_confirmed_and_no_invented_finish(self):
        path = self.journal(state="INTERRUPTED", finished_at=None, counts={},
                            events=[{"event": "BATCH_FINISHED", "counts": {"extracted": 5, "inserted": 3}},
                                    {"event": "BATCH_STARTED", "counts": {"inserted": 99}},
                                    {"event": "BATCH_FINISHED", "counts": {"extracted": 1, "inserted": 1}}])
        row = audit.row_from_journal(path, self.config)
        self.assertEqual((6, 4, None, "failed", "INTERRUPTED"),
                         tuple(row[k] for k in ("rows_read", "rows_loaded", "finished_at", "status", "error_message")))

    def test_scope_and_unfinished_filter(self):
        for updates in ({"state": "RUNNING"}, {"state": "STARTING"},
                        {"destination": "other.test.psg"},
                        {"destination": None, "state": "ERROR", "requested_table_id": None},
                        {"destination": None, "state": "BLOCKED", "requested_table_id": "elsewhere"}):
            self.assertIsNone(audit.row_from_journal(self.journal(**updates), self.config))

    def test_preconfiguration_error_attributed_to_explicit_requested_table(self):
        path = self.journal(destination=None, state="BLOCKED", reason="TABLA_NO_DISPONIBLE", counts={})
        row = audit.row_from_journal(path, self.config)
        self.assertEqual(("failed", "BLOCKED:TABLA_NO_DISPONIBLE", 0, 0),
                         tuple(row[k] for k in ("status", "error_message", "rows_read", "rows_loaded")))

    def test_untrusted_error_text_not_replicated(self):
        row = audit.row_from_journal(self.journal(state="ERROR", error_type="secret password /tmp/foo"),
                                     self.config)
        self.assertEqual("ERROR", row["error_message"])

    def test_invalid_identity_counts_and_timestamp(self):
        for updates in ({"id": "unrelated"}, {"counts": {"extracted": -1}},
                        {"counts": {"inserted": True}}, {"finished_at": "2026-12-20T08:00:12"}):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                audit.row_from_journal(self.journal(**updates), self.config)

    def test_disabled_no_connection_or_files(self):
        self.config_path.unlink()
        with patch.object(audit, "connect") as connect:
            self.assertEqual("DISABLED", self.report()["state"])
        connect.assert_not_called()
        self.assertFalse((self.logs / "postgres_audit").exists())

    def test_mismatched_cli_does_not_trigger_reporting(self):
        self.journal()
        with patch.object(audit, "connect") as connect:
            result = audit.report_pending(self.config_path, self.logs, requested_table_id="other")
        self.assertEqual("DISABLED_FOR_DESTINATION", result["state"])
        connect.assert_not_called()

    def test_receipt_after_commit_never_mutates_journal(self):
        path = self.journal()
        raw = path.read_bytes()
        with patch.object(audit, "connect", self.fake_connect), patch.object(audit, "send_row", self.fake_send):
            first = self.report()
        self.assertEqual(("OK", 1), (first["state"], first["reported"]))
        self.assertEqual(raw, path.read_bytes())
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         json.loads(self.receipt(path).read_text())["source_file_hash"])
        with patch.object(audit, "connect") as connect:
            second = self.report()
        connect.assert_not_called()
        self.assertEqual(("OK", 1, 0), (second["state"], second["already_reported"], second["reported"]))
        self.assertEqual(1, len(self.calls))

    def test_network_failure_retries_without_etl(self):
        path = self.journal()
        with patch.object(audit, "connect", side_effect=OSError("sensitive diagnostic")):
            report = self.report()
        self.assertEqual(("PENDING", 1, 0), (report["state"], report["queued"], report["reported"]))
        self.assertNotIn("sensitive", json.dumps(report))
        self.assertFalse(self.receipt(path).exists())
        with patch.object(audit, "connect", self.fake_connect), patch.object(audit, "send_row", self.fake_send):
            self.assertEqual("OK", self.report()["state"])
        self.assertTrue(self.receipt(path).exists())

    def test_failed_transaction_never_creates_receipt(self):
        path = self.journal()
        with patch.object(audit, "connect", self.fake_connect), patch.object(
                audit, "send_row", side_effect=RuntimeError("uncertain commit")):
            self.assertEqual("PENDING", self.report()["state"])
        self.assertFalse(self.receipt(path).exists())

    def test_commit_without_receipt_retries_same_identity_and_hash(self):
        path = self.journal()
        original_save = audit.save

        def save_with_failure(receipt, record):
            if receipt.parent.name == "receipts":
                raise OSError("crash after commit")
            original_save(receipt, record)

        with patch.object(audit, "connect", self.fake_connect), patch.object(audit, "send_row", self.fake_send):
            with patch.object(audit, "save", save_with_failure):
                self.assertEqual("PENDING", self.report()["state"])
            self.assertEqual("OK", self.report()["state"])
        self.assertEqual(2, len(self.calls))
        self.assertEqual(self.calls[0], self.calls[1])
        self.assertTrue(self.receipt(path).exists())

    def test_changed_local_evidence_after_receipt_detected_no_resend(self):
        path = self.journal()
        with patch.object(audit, "connect", self.fake_connect), patch.object(audit, "send_row", self.fake_send):
            self.report()
        path.write_bytes(path.read_bytes() + b"\n")
        with patch.object(audit, "connect") as connect:
            report = self.report()
        connect.assert_not_called()
        self.assertEqual("PENDING", report["state"])
        self.assertEqual("AuditConflict", report["failed"][0]["error_type"])

    def test_corrupt_local_journal_does_not_block_other_records(self):
        broken = self.journal()
        broken.write_text("{", encoding="utf-8")
        good = self.journal()
        with patch.object(audit, "connect", self.fake_connect), patch.object(audit, "send_row", self.fake_send):
            report = self.report()
        self.assertEqual(("PENDING", 1), (report["state"], report["reported"]))
        self.assertTrue(self.receipt(good).exists())
        self.assertFalse(self.receipt(broken).exists())

    def test_sql_uses_same_hash_and_no_update(self):
        row = audit.row_from_journal(self.journal(), self.config)
        conn = MagicMock()
        cur = conn.cursor.return_value.__enter__.return_value
        cur.fetchone.return_value = (row["source_file_hash"],)
        audit.send_row(conn, row)
        self.assertIn("ON CONFLICT (load_id) DO NOTHING", cur.execute.call_args_list[0].args[0])
        self.assertEqual(row, cur.execute.call_args_list[0].args[1])
        self.assertEqual((row["load_id"],), cur.execute.call_args_list[1].args[1])
        conn.transaction.return_value.__exit__.assert_called_once_with(None, None, None)
        cur.fetchone.return_value = ("different",)
        with self.assertRaises(audit.AuditConflict):
            audit.send_row(conn, row)

    def test_audit_failure_does_not_change_cli_status(self):
        path = self.journal(state="OK")
        args = ["run_psg_daily.py", "--input-root", "/synthetic", "--archive-dest", "/archive",
                "--mount", "/mount", "--table-id", "psg"]
        with patch.object(sys, "argv", args), patch.object(daily, "ROOT", self.root), patch.object(
                daily, "daily", return_value=path), patch.object(audit, "report_pending",
                side_effect=OSError("secret")), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            self.assertEqual(0, daily.main())
        self.assertIn("PSG AUDIT PENDING: OSError", err.getvalue())
        self.assertNotIn("secret", err.getvalue())
        self.assertEqual("OK", json.loads(path.read_text())["state"])

    def test_tunnel_uses_strict_identity_and_stops_foreground_process(self):
        proc = MagicMock()
        proc.poll.return_value = None
        popen = MagicMock()
        popen.return_value.__enter__.return_value = proc
        with patch.object(audit.subprocess, "Popen", popen), patch.object(
                audit.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)), patch.object(
                Path, "exists", return_value=True):
            with audit.tunnel(self.config):
                pass
        command = popen.call_args.args[0]
        self.assertIn("StrictHostKeyChecking=yes", command)
        self.assertIn("ExitOnForwardFailure=yes", command)
        self.assertIn("127.0.0.1:15432:127.0.0.1:5432", command)
        self.assertNotIn("-f", command)
        proc.terminate.assert_called_once()
        proc.wait.assert_called_once_with(timeout=5)

    def test_tunnel_early_failure_never_yields(self):
        proc = MagicMock()
        proc.poll.return_value = 1
        with patch.object(audit.subprocess, "Popen") as popen:
            popen.return_value.__enter__.return_value = proc
            with self.assertRaises(RuntimeError):
                with audit.tunnel(self.config):
                    self.fail("No debe usarse un túnel fallido")

    def test_concurrent_reporting_does_not_open_second_tunnel(self):
        self.journal()
        directory = self.logs / "postgres_audit"
        directory.mkdir()
        with (directory / ".audit.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with patch.object(audit, "connect") as connect:
                result = self.report()
            connect.assert_not_called()
        self.assertEqual("BUSY", result["state"])

    def test_valid_passfile_uses_explicit_loopback_and_no_password_argument(self):
        passfile = Path(self.config.pg_passfile)
        passfile.write_text("dummy", encoding="utf-8")
        passfile.chmod(0o600)
        driver = MagicMock()
        with patch.dict(sys.modules, {"psycopg": driver}), patch.dict(
                audit.os.environ, {"PGPASSWORD": ""}), patch.object(audit, "tunnel", self.fake_connect):
            with audit.connect(self.config):
                pass
        kwargs = driver.connect.call_args.kwargs
        self.assertEqual("127.0.0.1", kwargs["hostaddr"])
        self.assertEqual("127.0.0.1", kwargs["host"])
        self.assertEqual(str(passfile), kwargs["passfile"])
        self.assertNotIn("password", kwargs)

    def test_passfile_permissions_checked_before_connection(self):
        path = Path(self.config.pg_passfile)
        path.write_text("dummy", encoding="utf-8")
        path.chmod(0o644)
        with patch.object(audit, "tunnel") as tunnel:
            with self.assertRaises(PermissionError):
                with audit.connect(self.config):
                    self.fail("No conectar con credencial insegura")
        tunnel.assert_not_called()


if __name__ == "__main__":
    unittest.main()
