import contextlib
import csv
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from saaya.cli import main
from saaya.export import write_export
from saaya.journey import JourneyError, context, gps_quality
from saaya.sessions import SessionStore
from saaya.simulation import _snapshot


class JourneyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.path = self.folder / "db.sqlite3"
        self.store = SessionStore(self.path)

    def test_legacy_database_migrates(self):
        with sqlite3.connect(self.path) as con:
            con.execute("CREATE TABLE sessions (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, closed_at TEXT)")
            con.execute("INSERT INTO sessions VALUES ('legacy','2026-01-01T00:00:00+00:00',NULL)")
        self.assertIsNone(self.store.report("legacy")["journey"])
        self.store.set_journey("legacy", "walking", 20, 1200)
        self.assertEqual(self.store.report("legacy")["journey"]["distance_m"], 1200)

    def test_set_show_clear_updates_closed(self):
        sid = self.store.start()
        self.assertIsNone(self.store.journey(sid))
        self.store.finish(sid)
        self.store.set_journey(sid, "cycling", 20, 4500)
        self.assertEqual(self.store.journey(sid)["mode"], "cycling")
        self.store.set_journey(sid, "walking")
        self.assertIsNone(self.store.journey(sid)["distance_m"])
        self.store.clear_journey(sid)
        self.assertIsNone(self.store.journey(sid))

    def test_delete_cascades(self):
        sid = self.store.start()
        self.store.set_journey(sid, "walking", 5)
        self.store.delete(sid)
        with sqlite3.connect(self.path) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM journey_context").fetchone()[0], 0)

    def test_context_types(self):
        for args in [("unknown", True, None), ("walking", -1, 1), ("walking", 1500, 1),
                     ("walking", 1, 1000001), ("=formula", 1, 2)]:
            with self.assertRaises(JourneyError):
                context(*args)

    def test_export_json_privacy(self):
        sid = self.store.start()
        self.store.set_journey(sid, "walking", 5, 500)
        self.store.add(sid, _snapshot((2, 1), 3))
        path = self.folder / "summary.json"
        write_export(path, self.store.report(sid), "json")
        contents = json.loads(path.read_text())
        self.assertNotIn("session", contents)
        self.assertNotIn(sid, path.read_text())
        self.assertEqual(contents["journey"]["mode"], "walking")
        self.assertEqual(contents["analysis"]["snapshot_count"], 1)

    def test_export_csv_and_no_overwrite(self):
        sid = self.store.start()
        self.store.add(sid, _snapshot(None, None))
        path = self.folder / "summary.csv"
        write_export(path, self.store.report(sid), "csv", include_bookkeeping=True)
        original = path.read_bytes()
        with self.assertRaises(FileExistsError):
            write_export(path, self.store.report(sid), "csv")
        self.assertEqual(path.read_bytes(), original)
        with path.open() as source:
            row = next(csv.DictReader(source))
        self.assertEqual(row["session_id"], sid)
        self.assertEqual(row["wifi_cached_counts_min"], "")
        self.assertEqual(row["wifi_unavailable"], "1")
        if os.name != "nt":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_gps_retains_only_band(self):
        runner = Mock(return_value=Mock(returncode=0, stdout=json.dumps({
            "latitude": 12.345, "longitude": 67.89, "accuracy": 12.5, "provider": "gps"})))
        result = gps_quality(which=lambda _: "/fake/location", run=runner)
        self.assertEqual(result["accuracy_band"], "up_to_25_m")
        self.assertNotIn("latitude", result)
        self.assertNotIn("12.345", json.dumps(result))
        self.assertFalse(result["stored"])
        runner.assert_called_once_with(["/fake/location", "-p", "gps", "-r", "once"],
                                       capture_output=True, text=True, timeout=30, check=False)

    def test_gps_errors_no_raw_output(self):
        self.assertEqual(gps_quality(which=lambda _: None)["status"], "unavailable")
        run = Mock(side_effect=subprocess.TimeoutExpired("location", 30))
        self.assertEqual(gps_quality(which=lambda _: "location", run=run)["status"], "timeout")
        run = Mock(return_value=Mock(returncode=0, stdout='{"provider":"gps","accuracy":true}'))
        self.assertEqual(gps_quality(which=lambda _: "location", run=run)["status"], "insufficient_quality_data")
        run = Mock(return_value=Mock(returncode=0, stdout='{"error":"sensitive error"}'))
        self.assertNotIn("sensitive", json.dumps(gps_quality(which=lambda _: "location", run=run)))

    def test_gps_android_error_is_not_mislabeled_quality(self):
        run = Mock(return_value=Mock(returncode=0, stdout='{"API_ERROR":"Failed to get location"}'))
        result = gps_quality(which=lambda _: "location", run=run)
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["reason"], "no_fix_returned")
        self.assertNotIn("Failed to get location", json.dumps(result))
        run.return_value.stdout = '{"provider":"gps","accuracy":null}'
        self.assertEqual(gps_quality(which=lambda _: "location", run=run)["reason"], "accuracy_missing_or_invalid")

    def test_gps_requires_explicit_consent(self):
        with patch("saaya.cli.gps_quality") as check, contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["journey", "gps-check"])
        check.assert_not_called()

    def test_cli_export_and_journey(self):
        sid = self.store.start()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--db", str(self.path), "journey", "set", sid, "--mode", "walking"]), 0)
            target = self.folder / "export.json"
            self.assertEqual(main(["--db", str(self.path), "export", sid, str(target), "--format", "json"]), 0)
            self.assertEqual(main(["--db", str(self.path), "journey", "clear", sid, "--yes"]), 0)
        self.assertTrue(target.exists())
        self.assertIsNone(self.store.journey(sid))


if __name__ == "__main__":
    unittest.main()
