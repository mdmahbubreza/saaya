import contextlib
from datetime import datetime, timezone, timedelta
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from saaya.cli import main
from saaya.feasibility import ReportError
from saaya.sessions import SessionStore, SessionError
from saaya.simulation import _snapshot, simulate, SCENARIOS


class SessionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "data" / "store.sqlite3"
        self.store = SessionStore(self.path)

    def test_history_without_db_does_not_create_it(self):
        self.assertEqual(self.store.history(), [])
        self.assertFalse(self.path.exists())

    def test_add_finish_report_and_reopen(self):
        sid = self.store.start()
        self.assertEqual(self.store.add(sid, _snapshot((10, 5), 20)), 1)
        self.assertEqual(self.store.add(sid, _snapshot((20, 15), 40)), 2)
        self.store.finish(sid)
        self.store.finish(sid)
        other = SessionStore(self.path)
        result = other.report(sid)
        self.assertEqual(result["analysis"]["wifi"]["cached_counts"]["median"], 15)
        self.assertEqual(result["analysis"]["ble"]["event_counts"]["median"], 30)
        self.assertEqual(other.history()[0]["snapshot_count"], 2)
        self.assertIsNotNone(result["session"]["closed_at"])
        with self.assertRaises(SessionError):
            other.add(sid, _snapshot((1, 1), 2))

    def test_no_implicit_zero_for_failure(self):
        sid = self.store.start()
        self.store.add(sid, _snapshot(None, None))
        self.store.add(sid, _snapshot((4, 2), 9))
        result = self.store.report(sid)["analysis"]
        self.assertEqual(result["ble"]["event_counts"]["min"], 9)
        self.assertEqual(result["ble"]["statuses"]["permission_denied"], 1)

    def test_reject_unexpected_fields_before_storage(self):
        data = _snapshot((2, 1), 6)
        data["address"] = "not allowed"
        sid = self.store.start()
        with self.assertRaises(ReportError):
            self.store.add(sid, data)
        self.assertEqual(self.store.history()[0]["snapshot_count"], 0)

    def test_delete_cascades(self):
        sid = self.store.start()
        self.store.add(sid, _snapshot((2, 1), 6))
        self.store.delete(sid)
        self.assertEqual(self.store.history(), [])
        with sqlite3.connect(self.path) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0], 0)

    def test_retention_only_closed_expired(self):
        old = self.store.start()
        active = self.store.start()
        recent = self.store.start()
        self.store.finish(old)
        self.store.finish(recent)
        stamp = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat(timespec="seconds")
        with sqlite3.connect(self.path) as con:
            con.execute("UPDATE sessions SET closed_at = ? WHERE id = ?", (stamp, old))
            con.execute("UPDATE sessions SET created_at = ? WHERE id = ?", (stamp, active))
        self.assertEqual(self.store.purge_expired(), 1)
        self.assertEqual({r["id"] for r in self.store.history()}, {active, recent})

    @patch("saaya.sessions.MAX_SNAPSHOTS", 1)
    def test_snapshot_cap(self):
        sid = self.store.start()
        self.store.add(sid, _snapshot((1, 1), 1))
        with self.assertRaises(SessionError):
            self.store.add(sid, _snapshot((1, 1), 1))

    @patch("saaya.sessions.MAX_SESSIONS", 1)
    def test_session_cap(self):
        self.store.start()
        with self.assertRaises(SessionError):
            self.store.start()

    @unittest.skipIf(os.name == "nt", "POSIX file mode")
    def test_file_private_mode(self):
        self.store.start()
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_cli_workflow(self):
        def run(*args):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["--db", str(self.path), *args]), 0)
            return json.loads(out.getvalue())
        sid = run("session", "start")["session_id"]
        file = Path(self.tmp.name) / "report.json"
        file.write_text(json.dumps(_snapshot((2, 1), 6)))
        self.assertEqual(run("session", "add", sid, str(file))["snapshot"], 1)
        self.assertTrue(run("session", "finish", sid)["closed"])
        self.assertEqual(run("report", sid)["analysis"]["snapshot_count"], 1)
        self.assertEqual(run("history")[0]["id"], sid)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            run("session", "delete", sid)
        self.assertTrue(run("session", "delete", sid, "--yes")["deleted"])

    def test_simulation_is_not_stored(self):
        for scenario in SCENARIOS:
            self.assertEqual(simulate(scenario)["source"], "synthetic")
        with contextlib.redirect_stdout(io.StringIO()):
            main(["--db", str(self.path), "simulate", "--scenario", "empty"])
        self.assertFalse(self.path.exists())

    def test_notices(self):
        self.assertIn("freshness", " ".join(simulate("stale")["analysis"]["notices"]))
        self.assertIn("coverage is unknown", " ".join(simulate("empty")["analysis"]["notices"]))
        self.assertIn("independence is unknown", " ".join(simulate("repeat")["analysis"]["notices"]))
        self.assertIn("missing results are not zero", " ".join(simulate("failed")["analysis"]["notices"]))


if __name__ == "__main__":
    unittest.main()
