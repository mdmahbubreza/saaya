import contextlib
import csv
import xml.etree.ElementTree as ET
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

from saaya.cli import main
from saaya.export import write_export
from saaya.companion import ReportError, load_report
from saaya.feasibility import load_feasibility
from saaya.field import battery_result, evaluate
from saaya.sessions import SessionStore
from saaya.simulation import _snapshot


class FieldTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "session.db"
        self.trial = self.root / "trial.json"
        self.trial.write_text(json.dumps(_snapshot((9, 7), 3)))

    def test_field_cli_does_not_create_store(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rc = main(["--db", str(self.db), "field-test", str(self.trial),
                       "--battery", "30", "90", "88", "87", "84"])
        report = json.loads(output.getvalue())
        self.assertEqual(rc, 0)
        self.assertEqual(report["battery"]["difference_pp"], 1)
        self.assertEqual(report["both_tests_completed"], 1)
        self.assertNotIn("trial.json", output.getvalue())
        self.assertFalse(self.db.exists())

    def test_handset_features_only(self):
        cap = self.root / "setup.json"
        cap.write_text(json.dumps({
            "schema_version": 1, "android_api": 34, "mode": "android_capabilities",
            "sensor_data_collected": False,
            "features": dict(wifi=True, bluetooth=True, ble=True, gps=False),
            "permissions": dict.fromkeys(
                ["wifi_state", "bluetooth_scan", "fine_location", "notifications"], "granted")
        }))
        summary = evaluate([self.trial], cap)
        self.assertEqual(summary["capabilities"]["android_api"], 34)
        self.assertNotIn("permissions", summary["capabilities"])
        self.assertIsNone(summary["battery"])

    def test_nonconsecutive_repeated_content_and_failures(self):
        fail = self.root / "fail.json"
        fail.write_text(json.dumps(_snapshot(None, None)))
        result = evaluate([self.trial, fail, self.trial])
        self.assertEqual(result["repeated_contents"], 1)
        self.assertEqual(result["both_tests_completed"], 2)
        self.assertEqual(result["ble_statuses"]["permission_denied"], 1)
        self.assertIn("Android permissions", " ".join(result["review"]))

    def test_zero_is_distinct_from_missing(self):
        self.trial.write_text(json.dumps(_snapshot((0, 0), 0)))
        result = evaluate([self.trial])
        self.assertEqual(result["both_tests_completed"], 1)
        self.assertIn("coverage is unknown", " ".join(result["review"]))

    def test_batch_limit(self):
        for paths in ([], [self.trial] * 51):
            with self.assertRaises(ReportError):
                evaluate(paths)

    def test_invalid_battery_readings(self):
        for values in ((0, 82, 80, 70, 60), (10, 82, 85, 64, 58),
                       (10, 80, 76, 55, 60), (10, 102, 78, 80, -1)):
            with self.assertRaises(ReportError):
                battery_result(values)

    def test_negative_difference_is_preserved(self):
        self.assertEqual(battery_result((30, 90, 85, 80, 77))["difference_pp"], -2)

    def test_invalid_inputs_have_clean_errors(self):
        for payload in (b'9' * 5000, b'\xff', b'{"a":1,"a":1}', b'['*2000, b' ' * 8193):
            self.trial.write_bytes(payload)
            for load in (load_report, load_feasibility):
                with self.assertRaises(ReportError):
                    load(self.trial)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX only")
    def test_fifo_rejected(self):
        pipe = self.root / "stream"
        os.mkfifo(pipe)
        with self.assertRaises(ReportError):
            load_feasibility(pipe)

    def test_missing_report_db_is_not_created(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            main(["--db", str(self.db), "report", "missing"])
        self.assertFalse(self.db.exists())

    def test_report_can_read_during_reserved_write(self):
        store = SessionStore(self.db)
        sid = store.start()
        with contextlib.closing(sqlite3.connect(self.db)) as writer:
            writer.execute("BEGIN IMMEDIATE")
            self.assertEqual(store.report(sid)["analysis"]["snapshot_count"], 0)
            self.assertEqual(store.history()[0]["id"], sid)
            self.assertIsNone(store.journey(sid))

    def test_invalid_stored_report_returns_clean_error(self):
        store = SessionStore(self.db)
        sid = store.start()
        store.add(sid, _snapshot((1, 1), 0))
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE snapshots SET payload = ?", ('{"private":"secret',))
        err = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):
            main(["--db", str(self.db), "report", sid])
        self.assertNotIn("secret", err.getvalue())
        self.assertIn("Invalid report JSON", err.getvalue())

    def test_max_session_roundtrip(self):
        store = SessionStore(self.db)
        sid = store.start()
        for n in range(50):
            store.add(sid, _snapshot((n, n), n))
        self.assertEqual(store.report(sid)["analysis"]["ble"]["event_counts"]["median"], 24.5)

    def test_csv_bookkeeping_is_literal(self):
        store = SessionStore(self.db)
        sid = store.start()
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE sessions SET created_at = ' =1+1'")
        path = self.root / "file.csv"
        write_export(path, store.report(sid), "csv", include_bookkeeping=True)
        with path.open() as stream:
            self.assertEqual(next(csv.DictReader(stream))["session_created_at_utc"], "' =1+1")

    @unittest.skipUnless(os.name == "posix", "POSIX only")
    def test_symlink_db_rejected(self):
        target = self.root / "other.txt"
        target.write_text("unchanged")
        self.db.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "regular SQLite"):
            SessionStore(self.db).start()
        self.assertEqual(target.read_text(), "unchanged")

    def test_android_manifest_scope(self):
        android = "{http://schemas.android.com/apk/res/android}"
        root = ET.parse(Path(__file__).resolve().parents[1] / "android/app/src/main/AndroidManifest.xml")
        permissions = {item.attrib[android + "name"] for item in root.findall("uses-permission")}
        self.assertFalse({"android.permission.INTERNET", "android.permission.ACCESS_BACKGROUND_LOCATION",
                          "android.permission.READ_PHONE_STATE"} & permissions)
        self.assertEqual(root.find("application").attrib[android + "allowBackup"], "false")
        self.assertEqual(root.findall("application/service"), [])
