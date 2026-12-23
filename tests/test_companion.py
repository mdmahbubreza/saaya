import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from saaya.cli import main
from saaya.companion import load_report, ReportError


def valid():
    return {
        "schema_version": 1, "mode": "android_capabilities", "android_api": 34,
        "sensor_data_collected": False,
        "features": {"wifi": True, "bluetooth": True, "ble": True, "gps": False},
        "permissions": {"wifi_state": "not_granted", "bluetooth_scan": "not_granted",
                        "fine_location": "not_granted", "notifications": "not_granted"}
    }


class ReportTests(unittest.TestCase):
    def parse(self, data):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            path.write_text(data if isinstance(data, str) else json.dumps(data))
            return load_report(str(path))

    def test_valid_report(self):
        self.assertEqual(self.parse(valid()), valid())

    def test_unknown_field_rejected(self):
        report = valid()
        report["device_id"] = "unexpected"
        with self.assertRaises(ReportError):
            self.parse(report)

    def test_duplicate_field_rejected(self):
        with self.assertRaises(ReportError):
            self.parse('{"schema_version":1,"schema_version":1}')

    def test_payload_rejected(self):
        report = valid()
        report["sensor_data_collected"] = True
        with self.assertRaises(ReportError):
            self.parse(report)

    def test_bool_is_not_api_integer(self):
        report = valid()
        report["android_api"] = True
        with self.assertRaises(ReportError):
            self.parse(report)

    def test_invalid_applicability(self):
        report = valid()
        report["permissions"]["bluetooth_scan"] = "not_applicable"
        with self.assertRaises(ReportError):
            self.parse(report)

    def test_legacy_applicability(self):
        report = valid()
        report["android_api"] = 30
        report["permissions"]["bluetooth_scan"] = "not_applicable"
        report["permissions"]["notifications"] = "not_applicable"
        self.assertEqual(self.parse(report), report)

    def test_size_limit(self):
        with self.assertRaises(ReportError):
            self.parse(" " * 8193)

    def test_cli_import(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            path.write_text(json.dumps(valid()))
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(main(["doctor", "--companion-report", str(path), "--json"]), 0)
            self.assertEqual(json.loads(stream.getvalue())["companion"], valid())


if __name__ == "__main__":
    unittest.main()
