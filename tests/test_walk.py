"""Synthetic stop sequences and disposable helper processes. No radio access."""
import contextlib
import csv
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from saaya import wifi
from saaya.cli import main
from saaya.companion import ReportError
from saaya.dashboard import run_dashboard
from saaya.export import write_export
from saaya.sessions import SessionStore
from saaya.walk import Walk, MAX_SECONDS, run_walk, render_summary

NOW = 5_000_000_000
KEY = b"test"
SECRET = "Private-Name"


def row(n=1, age=0):
    return {"bssid": f"02:aa:bb:cc:dd:{n:02x}", "ssid": SECRET, "timestamp": NOW - age}


def data(*rows):
    return json.dumps(rows).encode()


def stop(walk, when, *values):
    return walk.compare(lambda key: (when, frozenset(values)))


class WifiTests(unittest.TestCase):
    def test_freshness_boundary_deduplication_and_randomization(self):
        raw = data(row(), row(), row(2, 60_000_000), row(3, 60_000_001), row(4, -1),
                   dict(row(), timestamp=True), dict(row(), timestamp=0))
        result = wifi.fresh_tokens(raw, NOW, KEY)
        self.assertEqual(len(result), 2)
        self.assertEqual(result, wifi.fresh_tokens(data(row(), row(2)), NOW, KEY))
        self.assertFalse(result & wifi.fresh_tokens(raw, NOW, b"other"))
        self.assertNotIn(SECRET, repr(result))

    def test_placeholder_and_invalid_addresses(self):
        for address in ["00:00:00:00:00:00", "02:00:00:00:00:00", "ff:ff:ff:ff:ff:ff",
                        "01:01:02:03:04:05", "wrong", None, 6]:
            with self.assertRaises(wifi.Unavailable):
                wifi.fresh_tokens(data(dict(row(), bssid=address)), NOW, KEY)

    def test_no_private_fields_in_errors(self):
        for raw in [b"[]", b"{}", b"null", b"[1]", b"\xff", b'[{"a":1,"a":1}]',
                    b'{"API_ERROR":"Private-Name"}', b"["*2000, data(row(1, 80_000_000))]:
            with self.assertRaises(wifi.Unavailable) as raised:
                wifi.fresh_tokens(raw, NOW, KEY)
            self.assertNotIn(SECRET, str(raised.exception))

    def test_no_helper(self):
        with patch("saaya.wifi.shutil.which", return_value=None):
            self.assertEqual(wifi.readiness()["status"], "unavailable")

    def test_no_age_assumption(self):
        with patch("saaya.wifi._read_cache", return_value=data(row())), \
                patch("saaya.wifi.time.clock_gettime_ns", side_effect=ValueError, create=True):
            self.assertEqual(wifi.readiness()["status"], "unavailable")

    def test_real_subprocess_shape(self):
        with tempfile.TemporaryDirectory() as tmp, patch("saaya.wifi.boot_time", return_value=NOW):
            exe = Path(tmp) / "termux-wifi-scaninfo"
            exe.write_text(f"#!{sys.executable}\nimport sys\nassert len(sys.argv)==1\nprint({data(row(), row(2), row(3)).decode()!r})\n")
            exe.chmod(0o700)
            with patch("saaya.wifi.shutil.which", return_value=str(exe)):
                result = wifi.readiness()
            self.assertEqual(result["status"], "ready")
            self.assertNotIn(SECRET, str(result))

    @unittest.skipUnless(os.name == "posix", "POSIX helper")
    def test_bounded_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "termux-wifi-scaninfo"
            for script in ["echo Private-Name >&2; exit 3", "sleep 5", "echo '0123456789'"]:
                exe.write_text("#!/bin/sh\n" + script)
                exe.chmod(0o700)
                with patch("saaya.wifi.shutil.which", return_value=str(exe)), \
                        patch("saaya.wifi.TIMEOUT", 0.15), patch("saaya.wifi.LIMIT", 8):
                    result = wifi.readiness()
                    self.assertEqual(result["status"], "unavailable")
                    self.assertNotIn(SECRET, str(result))
                    if "sleep" in script:
                        self.assertIn("timed out", result["detail"])

    def test_doctor_consent(self):
        with patch("saaya.cli.readiness") as ready, contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            main(["doctor"])
            for option in ("--yes", "--check-wifi"):
                with self.assertRaises(SystemExit):
                    main(["doctor", option])
            ready.assert_not_called()

    def test_doctor_readiness_codes(self):
        for raw, status, code in [(data(), "unavailable", 1), (data(row()), "sparse", 1),
                                  (data(row(), row(2), row(3)), "ready", 0)]:
            output = io.StringIO()
            with patch("saaya.wifi._read_cache", return_value=raw), \
                    patch("saaya.wifi.boot_time", return_value=NOW), contextlib.redirect_stdout(output):
                self.assertEqual(main(["doctor", "--json", "--check-wifi", "--yes"]), code)
            self.assertEqual(json.loads(output.getvalue())["wifi_readiness"]["status"], status)
            self.assertNotIn(SECRET, output.getvalue())


class ComparisonTests(unittest.TestCase):
    def test_three_distinct_stops(self):
        walk = Walk()
        stop(walk, 0, 1, 2, 3)
        stop(walk, 90, 1, 4, 5)
        self.assertIsNone(walk.summary.get("identifiers"))
        self.assertEqual(walk.summary["comparisons"], 0)
        self.assertIn("REVIEW", stop(walk, 180, 1, 6, 7))
        stop(walk, 270, 8, 9, 10)
        self.assertEqual(walk.summary["repeat_windows"], 1)
        self.assertEqual(walk.summary["comparisons"], 2)

    def test_pairwise_overlap_is_not_a_repeat(self):
        walk = Walk()
        stop(walk, 0, 1, 2, 3)
        stop(walk, 90, 1, 4, 5)
        stop(walk, 180, 2, 4, 7)
        self.assertEqual(walk.summary["comparisons"], 1)
        self.assertEqual(walk.summary["repeat_windows"], 0)

    def test_short_interval_sparse_similar_and_return_are_skipped(self):
        walk = Walk()
        stop(walk, 0, 1, 2, 3)
        self.assertIn("Skipped", stop(walk, 89, 1, 4, 5))
        self.assertIn("Skipped", stop(walk, 90, 2, 3))
        self.assertIn("Skipped", stop(walk, 90, 1, 2, 4))
        stop(walk, 90, 1, 4, 5)
        self.assertIn("Skipped", stop(walk, 180, 1, 2, 3))
        self.assertEqual(walk.summary["wifi_samples"], 2)
        self.assertEqual(walk.summary["comparisons"], 0)

    def test_old_stops_expire(self):
        walk = Walk()
        stop(walk, 0, 1, 2, 3)
        stop(walk, 90, 1, 4, 5)
        self.assertNotIn("REVIEW", stop(walk, 1201, 1, 6, 7))
        self.assertEqual(walk.summary["comparisons"], 0)

    def test_cap_and_clear(self):
        walk = Walk()
        stop(walk, 0, 1, 2, 3)
        for _ in range(60):
            walk.check_in(False)
        reader = Mock()
        walk.compare(reader)
        reader.assert_not_called()
        self.assertEqual(walk.summary["check_ins"], 49)
        walk.clear()
        self.assertFalse(walk._recent)
        self.assertFalse(walk._key)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = SessionStore(self.root / "test.db")
        self.output = []

    def walk(self, answers, **kwargs):
        return run_walk(self.store, read=Mock(side_effect=answers), write=self.output.append, **kwargs)

    def test_discard_or_cancel_no_side_effects(self):
        reader = Mock()
        self.walk(["w", "", "c", "s", "n", "q"], reader=reader)
        self.walk(["c", KeyboardInterrupt()])
        self.walk(["!", EOFError()])
        reader.assert_not_called()
        self.assertFalse(self.store.path.exists())

    def test_time_limit_and_empty_save(self):
        reader = Mock()
        self.walk(["w", "y", "s", "q"], reader=reader, clock=Mock(side_effect=[0, 1, MAX_SECONDS]))
        reader.assert_not_called()
        self.assertFalse(self.store.path.exists())

    def test_unavailable_is_not_an_observation(self):
        reader = Mock(side_effect=wifi.Unavailable("Unavailable"))
        sid = self.walk(["w", "y", "!", "s", "y"], reader=reader)
        value = self.store.report(sid)["walk"]
        self.assertEqual(value["concerns"], 1)
        self.assertEqual(value["wifi_samples"], 0)
        self.assertIn("Insufficient", render_summary(value))

    def test_saved_data_and_exports_never_include_identifiers(self):
        def reader(key):
            n = next(index)
            raw = data(row(), row(n*2+2), row(n*2+3))
            return n*100, wifi.fresh_tokens(raw, NOW, key)
        index = iter(range(3))
        sid = self.walk(["w", "y"]*3 + ["s", "y"], reader=reader)
        report = self.store.report(sid)
        self.assertEqual(report["walk"]["repeat_windows"], 1)
        self.assertIsNotNone(report["session"]["closed_at"])
        content = str(self.output) + str(report) + repr(self.store.path.read_bytes())
        for fmt in ("csv", "json"):
            target = self.root / ("out." + fmt)
            write_export(target, report, fmt)
            content += target.read_text()
            self.assertNotIn(sid, target.read_text())
        with (self.root / "out.csv").open() as file:
            self.assertEqual(next(csv.DictReader(file))["walk_repeat_windows"], "1")
        self.assertNotIn(row()["bssid"], content)
        self.assertNotIn(SECRET, content)
        self.store.delete(sid)
        with sqlite3.connect(self.store.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM walk_summaries").fetchone()[0], 0)

    def test_failed_save_keeps_walk_for_retry(self):
        with patch.object(self.store, "start", side_effect=[sqlite3.OperationalError("busy"), "saved"]) as save:
            self.assertEqual(self.walk(["c", "s", "y", "s", "y"]), "saved")
        self.assertEqual(save.call_count, 2)
        self.assertEqual(save.call_args.kwargs["walk"]["check_ins"], 1)

    def test_unexpected_data_rejected(self):
        value = Walk().summary
        for bad in ({"secret": "x"}, {"wifi_samples": True}, {"check_ins": 1, "concerns": 2},
                    {"wifi_samples": 3, "comparisons": 3}, {"check_ins": -1}):
            with self.assertRaises(ReportError):
                self.store.start(walk={**value, **bad})
        self.assertFalse(self.store.path.exists())

    def test_previous_session_remains_readable(self):
        sid = self.store.start()
        with sqlite3.connect(self.store.path) as db:
            db.execute("DROP TABLE walk_summaries")
        self.assertNotIn("walk", self.store.report(sid))
        self.walk(["c", "s", "y"])
        self.assertEqual(len(self.store.history()), 2)
        self.assertNotIn("walk", self.store.report(sid))

    def test_dashboard_entry_and_manual_only(self):
        with patch("saaya.wifi._read_cache", side_effect=AssertionError):
            run_dashboard(self.store, read=Mock(side_effect=["t", "w", "c", "!", "s", "y", "q"]),
                          write=self.output.append)
        self.assertIn("Unknown tracker alerts", " ".join(" ".join(self.output).split()))
        self.assertIn("Concerns marked 1", " ".join(self.output))

    def test_demo_and_help_no_storage_or_radio(self):
        with patch("saaya.wifi._read_cache", side_effect=AssertionError), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            main(["--db", str(self.store.path), "walk", "--demo"])
            main(["tracker-help"])
        self.assertIn("SYNTHETIC", output.getvalue())
        self.assertFalse(self.store.path.exists())
