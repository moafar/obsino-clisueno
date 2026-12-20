"""Pruebas sintéticas del supervisor; nunca se llama a BigQuery ni al extractor real."""
from datetime import date
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, call
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import run_psg_daily as runner
from scripts.psg_state import psg_lock


class DailyTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.mount = base / "documents"
        self.root = self.mount / "source"
        self.archive = self.mount / "archive"
        self.staging = base / "staging"
        self.logs = base / "logs"
        self.credential = base / "key.json"
        self.contract = base / "psg.yaml"
        self.credential.write_text("{}")
        self.contract.write_text(f"load:\n  project_id: synthetic\n  dataset_id: test\n  service_account_json: {self.credential}\n")
        for p in (self.root / "2026" / "NOVIEMBRE", self.root / "2026" / "DICIEMBRE",
                  self.archive, self.staging):
            p.mkdir(parents=True)
        self.calls = []
        self.failure = None
        self.fail_always = False
        for p in (patch.object(runner, "CONTRACT", self.contract),
                  patch.object(runner.os.path, "ismount", return_value=True),
                  patch.object(runner.subprocess, "check_output", return_value="a" * 40),
                  patch.object(runner.subprocess, "run", side_effect=self.cli),
                  patch.object(runner.time, "sleep")):
            obj = p.start()
            self.addCleanup(p.stop)
            if p.attribute == "sleep":
                self.sleep = obj

    def execute(self, day=date(2026, 12, 20)):
        path = runner.daily(self.root, self.archive, self.mount, "psg",
                            day=day, staging=self.staging, logs=self.logs)
        return runner.read_record(path)

    def state_path(self, run_id):
        return self.staging / "psg_runs" / run_id / "run.json"

    def record(self, run_id, source, state="OK", stages=None, error=None):
        path = self.state_path(run_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        parquet = self.staging / f"extract_psg_{run_id}_transformed.parquet"
        record = {"id": run_id, "state": state, "destination": "synthetic.test.psg",
                  "paths": {"source": str(source), "archive": str(self.archive),
                            "mount": str(self.mount), "csv": str(self.staging / f"extract_psg_{run_id}.csv"),
                            "parquet": str(parquet), "load_state": str(parquet.with_suffix(".load-state.json"))},
                  "stages": stages or {}, "counts": {"inserted": 2, "extracted": 2},
                  "audit": {"state": "OK"}, "error": error, "job_id": "psg_" + "a" * 64}
        path.write_text(json.dumps(record))
        return record

    def load_journal(self, record, state):
        path = Path(record["paths"]["load_state"])
        path.write_text(json.dumps({"state": state, "table": "synthetic.test.psg",
                                    "source": record["paths"]["parquet"]}))

    def cli(self, command, **options):
        def arg(flag):
            return command[command.index(flag)+1]
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertFalse(options["check"])
        fd = options["pass_fds"][0]
        self.assertEqual(options["env"]["PSG_LOCK_FD"], str(fd))
        self.assertEqual(os.fstat(fd).st_ino, (self.staging / ".psg-run.lock").stat().st_ino)
        # Otro descriptor independiente no puede entrar mientras el padre mantiene el bloqueo.
        with self.assertRaisesRegex(RuntimeError, "proceso PSG activo"):
            with psg_lock(self.staging, blocking=False):
                pass
        resume = "--resume" in command
        run_id = arg("--resume" if resume else "--execution-id")
        source = (Path(runner.read_record(self.state_path(run_id))["paths"]["source"])
                  if resume else Path(arg("--input")))
        self.calls.append(("resume" if resume else "new", run_id, source.name))
        failure = self.failure if (self.fail_always or len(self.calls) == 1) else None
        if failure == "load_unknown":
            record = self.record(run_id, source, "ERROR", {"extract_audit":{"state":"OK"},
                          "transform":{"state":"OK"}, "load":{"state":"ERROR"}},
                          {"type":"CalledProcessError"})
            self.load_journal(record, "UNKNOWN")
            return subprocess.CompletedProcess(command, 1)
        if failure == "load_failed":
            record = self.record(run_id, source, "ERROR", {"load":{"state":"ERROR"}},
                                 {"type":"CalledProcessError"})
            self.load_journal(record, "FAILED")
            return subprocess.CompletedProcess(command, 1)
        if failure == "load_no_journal":
            self.record(run_id, source, "ERROR", {"load":{"state":"ERROR"}},
                        {"type":"CalledProcessError"})
            return subprocess.CompletedProcess(command, 1)
        if failure == "precheck":
            self.record(run_id, source, "ERROR", {}, {"type":"ValueError"})
            return subprocess.CompletedProcess(command, 1)
        if failure == "extract_error":
            self.record(run_id, source, "ERROR", {"extract_audit":{"state":"ERROR"}},
                        {"type":"CalledProcessError"})
            return subprocess.CompletedProcess(command, 1)
        if resume:
            old = runner.read_record(self.state_path(run_id))
            if Path(old["paths"]["load_state"]).exists():
                self.load_journal(old, "LOADED")
        record = self.record(run_id, source, "OK")
        if failure == "empty":
            record["state"] = "EMPTY"
            record["counts"] = {"extracted": 0}
            self.state_path(run_id).write_text(json.dumps(record))
        return subprocess.CompletedProcess(command, 0)

    def test_missing_contract_still_records_failure(self):
        self.contract.unlink()
        result = self.execute()
        self.assertEqual("ERROR", result["state"])
        self.assertEqual("FileNotFoundError", result["error_type"])
        self.assertEqual([], self.calls)

    def test_calendar_boundary(self):
        self.assertEqual([(2026,12),(2027,1)], runner.months_for(date(2027,1,1)))
        self.assertEqual([(2026,11),(2026,12)], runner.months_for(date(2026,12,20)))

    def test_two_months_and_event_totals(self):
        result = self.execute()
        self.assertEqual("OK", result["state"])
        self.assertEqual(["NOVIEMBRE", "DICIEMBRE"], [c[2] for c in self.calls])
        self.assertEqual(4, result["counts"]["inserted"])
        self.assertEqual("a"*40, result["git_revision"])
        self.assertEqual("2026-12-20", result["date_colombia"])
        self.assertTrue(result["elapsed_s"] >= 0)
        self.assertEqual(2, sum(e["event"] == "BATCH_FINISHED" for e in result["events"]))

    def test_empty_valid(self):
        self.failure = "empty"
        self.fail_always = True
        result = self.execute()
        self.assertEqual("EMPTY", result["state"])
        self.assertEqual(0, result["counts"]["extracted"])

    def test_absent_month_warning(self):
        (self.root / "2026" / "DICIEMBRE").rmdir()
        result = self.execute()
        self.assertEqual("WARNING", result["state"])
        self.assertEqual(["NOVIEMBRE"], [c[2] for c in self.calls])
        self.assertIn("PERIOD_ABSENT", [e["event"] for e in result["events"]])

    def test_load_unknown_resume_same_id(self):
        self.failure = "load_unknown"
        result = self.execute()
        self.assertEqual("OK", result["state"])
        self.assertEqual(["new", "resume", "new"], [c[0] for c in self.calls])
        self.assertEqual(self.calls[0][1], self.calls[1][1])
        self.sleep.assert_called_once_with(300)

    def test_retry_exhausted_across_invocations(self):
        self.failure = "load_unknown"
        self.fail_always = True
        result = self.execute()
        self.assertEqual("BLOCKED", result["state"])
        self.assertEqual("REINTENTOS_AGOTADOS", result["reason"])
        self.assertEqual(["new", "resume", "resume", "resume"], [c[0] for c in self.calls])
        self.assertEqual([call(300), call(900), call(1800)], self.sleep.call_args_list)
        result = self.execute()
        self.assertEqual("BLOCKED", result["state"])
        self.assertEqual(4, len(self.calls))

    def test_permanent_or_without_evidence_blocks(self):
        for failure in ("extract_error", "load_failed", "load_no_journal"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as d:
                self.staging, self.logs = Path(d)/"staging", Path(d)/"logs"
                self.staging.mkdir()
                self.calls.clear()
                self.sleep.reset_mock()
                self.failure = failure
                self.assertEqual("BLOCKED", self.execute()["state"])
                self.assertEqual(1, len(self.calls))
                self.sleep.assert_not_called()

    def test_manual_unfinished_blocks(self):
        run_id = runner.new_id()
        self.record(run_id, self.root / "2026" / "NOVIEMBRE", "ERROR", {"extract_audit":{"state":"ERROR"}})
        result = self.execute()
        self.assertEqual("BLOCKED", result["state"])
        self.assertEqual(run_id, result["blocked_run_id"])
        self.assertEqual([], self.calls)

    def test_inert_manual_precheck_does_not_block(self):
        self.record(runner.new_id(), self.root / "2026" / "NOVIEMBRE", "ERROR")
        self.assertEqual("OK", self.execute()["state"])
        self.assertEqual(2, len(self.calls))

    def test_inert_automatic_precheck_blocks_today_not_forever(self):
        self.failure = "precheck"
        self.assertEqual("PRECHECK_FALLIDO_SIN_EXTRACCION", self.execute()["reason"])
        self.failure = None
        self.assertEqual("OK", self.execute()["state"])
        self.assertEqual(3, len(self.calls))

    def test_inert_requires_absence_of_artifacts(self):
        run_id = runner.new_id()
        record = self.record(run_id, self.root / "2026" / "NOVIEMBRE", "ERROR")
        Path(record["paths"]["csv"]).write_text("synthetic")
        self.assertEqual("EJECUCION_NO_AUTOMATICA_PENDIENTE", self.execute()["reason"])
        self.assertEqual([], self.calls)

    def test_abrupt_interruption_recovers_prior_month_outside_window(self):
        journal = runner.Journal(self.logs, date(2026,10,20), "synthetic.test.psg")
        run_id = runner.new_id()
        source = self.root / "2026" / "OCTUBRE"
        source.mkdir()
        journal.data["state"] = "RUNNING"
        journal.event("BATCH_STARTED", run_id=run_id, source=str(source))
        self.record(run_id, source, "RUNNING", {"extract_audit":{"state":"RUNNING"}})
        (self.state_path(run_id).parent / "extract.checkpoint.json").write_text("{}")
        result = self.execute()
        self.assertEqual("OK", result["state"])
        self.assertEqual(("resume", run_id, "OCTUBRE"), self.calls[0])
        self.assertEqual("INTERRUPTED", runner.read_record(journal.path)["state"])

    def test_missing_checkpoint_blocks(self):
        journal = runner.Journal(self.logs, date(2026,12,19), "synthetic.test.psg")
        run_id = runner.new_id()
        source = self.root / "2026" / "NOVIEMBRE"
        journal.event("BATCH_STARTED", run_id=run_id, source=str(source))
        self.record(run_id, source, "RUNNING", {"extract_audit":{"state":"RUNNING"}})
        self.assertEqual("INVENTARIO_EXTRACCION_NO_CONFIRMADO", self.execute()["reason"])
        self.assertEqual([], self.calls)

    def test_missing_manifest_blocks(self):
        journal = runner.Journal(self.logs, date(2026,12,19), "synthetic.test.psg")
        run_id = runner.new_id()
        journal.event("BATCH_STARTED", run_id=run_id, source=str(self.root / "2026" / "NOVIEMBRE"))
        result = self.execute()
        self.assertEqual("MANIFIESTO_DE_LOTE_NO_LOCALIZADO", result["reason"])
        self.assertEqual([], self.calls)

    def test_previous_terminal_reconciled_without_resend(self):
        journal = runner.Journal(self.logs, date(2026,12,19), "synthetic.test.psg")
        run_id = runner.new_id()
        source = self.root / "2026" / "NOVIEMBRE"
        journal.event("BATCH_STARTED", run_id=run_id, source=str(source))
        self.record(run_id, source)
        result = self.execute()
        self.assertEqual("OK", result["state"])
        self.assertEqual(["new", "new"], [c[0] for c in self.calls])
        self.assertTrue(any(e.get("run_id") == run_id and e["event"] == "BATCH_FINISHED" for e in result["events"]))

    def test_orphan_load_blocks(self):
        (self.staging / "manual.load-state.json").write_text(json.dumps({"table":"synthetic.test.psg", "state":"UNKNOWN"}))
        self.assertEqual("CARGA_PENDIENTE_SIN_EJECUCION_AUTOMATICA", self.execute()["reason"])
        self.assertEqual([], self.calls)

    def test_shared_lock_skips(self):
        with psg_lock(self.staging, blocking=False):
            result = self.execute()
        self.assertEqual("SKIPPED_LOCKED", result["state"])
        self.assertEqual([], self.calls)

    def test_mount_temporarily_unavailable(self):
        with patch.object(runner.os.path, "ismount", side_effect=[False, True]):
            result = self.execute()
        self.assertEqual("OK", result["state"])
        self.sleep.assert_called_once_with(300)

    def test_recent_file_defers_batch(self):
        p = self.root / "2026" / "NOVIEMBRE" / "synthetic.doc"
        p.write_text("test")
        os.utime(p, (time.time(), time.time()))
        result = self.execute()
        self.assertEqual("DOCUMENTOS_RECIENTES", result["reason"])
        self.assertEqual([], self.calls)
        self.assertEqual([call(300), call(900), call(1800)], self.sleep.call_args_list)


if __name__ == "__main__":
    unittest.main()
