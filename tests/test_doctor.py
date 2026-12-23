import contextlib
import io
import json
import unittest
from unittest.mock import patch

from saaya.cli import main
from saaya.doctor import android_api_level, diagnose


class DoctorTests(unittest.TestCase):
    def test_desktop_is_not_mislabeled_as_termux(self):
        result = diagnose(env={}, which=lambda _: None)
        checks = {c["name"]: c["status"] for c in result["checks"]}
        self.assertEqual(checks["termux"], "not_detected")
        self.assertEqual(checks["android_api"], "unknown")
        self.assertFalse(result["sensor_data_collected"])

    def test_termux_mock_reports_only_availability(self):
        result = diagnose(env={"TERMUX_VERSION": "test"},
                          which=lambda command: "/fake/" + command,
                          read_api=lambda: 34)
        checks = {c["name"]: c["status"] for c in result["checks"]}
        self.assertEqual(checks["termux"], "detected")
        self.assertEqual(checks["wifi"], "command_present")
        self.assertEqual(checks["ble_bridge"], "report_import_only")
        self.assertFalse(result["sensor_data_collected"])

    @patch("saaya.doctor.subprocess.run")
    def test_only_allowlisted_os_property_is_read(self, run):
        run.return_value.stdout = "34\n"
        self.assertEqual(android_api_level(lambda _: "/system/bin/getprop"), 34)
        self.assertEqual(run.call_args.args[0], ["/system/bin/getprop", "ro.build.version.sdk"])

    @patch("saaya.doctor.subprocess.run")
    def test_invalid_property_is_not_exposed(self, run):
        run.return_value.stdout = "invalid"
        self.assertIsNone(android_api_level(lambda _: "/system/bin/getprop"))

    @patch("saaya.doctor.subprocess.run", side_effect=OSError)
    def test_property_failure_is_handled(self, run):
        self.assertIsNone(android_api_level(lambda _: "/system/bin/getprop"))

    def test_json_output(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(main(["doctor", "--json"]), 0)
        data = json.loads(stream.getvalue())
        self.assertEqual(data["schema_version"], 1)
        self.assertFalse(data["sensor_data_collected"])

    def test_missing_command_is_not_claimed_available(self):
        result = diagnose(env={}, which=lambda _: None, read_api=lambda: None)
        self.assertEqual(next(c for c in result["checks"] if c["name"] == "location")["status"],
                         "command_missing")


if __name__ == "__main__":
    unittest.main()
