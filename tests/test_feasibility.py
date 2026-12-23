import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from saaya.cli import main
from saaya.feasibility import load_feasibility, ReportError


def sample():
    return {"schema_version": 1, "mode": "aggregate_sensor_feasibility",
            "identifiers_retained": False,
            "wifi": {"status": "completed", "cached_access_points": 12, "fresh_access_points": 8},
            "ble": {"status": "completed", "advertisement_events": 36, "window_seconds": 10}}


class FeasibilityTests(unittest.TestCase):
    def parse(self, data):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.json"
            path.write_text(json.dumps(data))
            return load_feasibility(str(path))

    def test_valid(self):
        self.assertEqual(self.parse(sample()), sample())

    def test_no_identifiers(self):
        data = sample()
        data["ble"]["address"] = "example"
        with self.assertRaises(ReportError):
            self.parse(data)

    def test_fresh_count_cannot_exceed_total(self):
        data = sample()
        data["wifi"]["fresh_access_points"] = 50
        with self.assertRaises(ReportError):
            self.parse(data)

    def test_boolean_not_count(self):
        data = sample()
        data["ble"]["advertisement_events"] = True
        with self.assertRaises(ReportError):
            self.parse(data)

    def test_incomplete_has_no_count(self):
        data = sample()
        data["ble"]["status"] = "canceled"
        with self.assertRaises(ReportError):
            self.parse(data)
        data["ble"]["advertisement_events"] = None
        data["ble"]["window_seconds"] = None
        self.assertEqual(self.parse(data), data)

    def test_running_not_exportable(self):
        data = sample()
        data["ble"]["status"] = "running"
        data["ble"]["advertisement_events"] = None
        data["ble"]["window_seconds"] = None
        with self.assertRaises(ReportError):
            self.parse(data)

    def test_wrong_window_rejected(self):
        data = sample()
        data["ble"]["window_seconds"] = 60
        with self.assertRaises(ReportError):
            self.parse(data)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.json"
            path.write_text(json.dumps(sample()))
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(main(["feasibility", str(path)]), 0)
            self.assertIn("Advertisement events in 10 seconds: 36", stream.getvalue())
            self.assertIn("not distinct devices", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
