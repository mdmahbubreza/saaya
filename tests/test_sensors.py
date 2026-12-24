import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from saaya import sensors, wifi
from saaya.cli import main
from saaya.dashboard import run_dashboard
from saaya.sessions import SessionStore
from saaya.terminal import Theme

def fix(lat=18.5, lon=73.8, accuracy=5, age=0, **extra):
    return json.dumps(dict(provider="gps", latitude=lat, longitude=lon, accuracy=accuracy,
                           elapsedMs=age, **extra))

def gps_pair(first, second, *, timing=(0, 5)):
    return sensors.gps_context(reader=Mock(side_effect=[first, second]),
                               sleep=lambda _: None, clock=Mock(side_effect=timing))

def frames(vectors):
    return "\n".join(json.dumps({"Linear Acceleration Sensor": {"values": v}}, indent=2)
                     for v in vectors)

def motion_sample(vectors):
    return sensors.motion_context(reader=Mock(side_effect=[
        '{"sensors":["Linear Acceleration Sensor"]}', frames(vectors)
    ]))

class SensorsTests(unittest.TestCase):
    def test_gps_displacement_not_coordinates(self):
        result = gps_pair(fix(), fix(lat=18.501))
        self.assertEqual(result["status"], "estimated")
        self.assertEqual(result["movement"], "displacement_observed")
        self.assertEqual(result["displacement_band"], "100_to_500_m")
        self.assertNotIn("18.5", json.dumps(result))
        self.assertNotIn("73.8", json.dumps(result))

    def test_gps_noise_and_stale_second_fix(self):
        result = gps_pair(fix(accuracy=25), fix(lat=18.5002, accuracy=25))
        self.assertEqual(result["movement"], "no_resolved_displacement")
        self.assertIsNone(result["displacement_band"])
        result = gps_pair(fix(), fix(age=6000))
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["movement"], "unknown")
        self.assertEqual(result["second_fix_status"], "no_usable_data")

    def test_gps_bad_data_missing_age_or_permission(self):
        for raw in ('{"API_ERROR":"private details"}', fix(lat=91),
                    fix(accuracy=float("nan")), '{"provider":"gps"}'):
            with self.subTest(raw=raw):
                result = sensors.gps_context(reader=Mock(return_value=raw))
                self.assertEqual(result["movement"], "unknown")
                self.assertIsNone(result["accuracy_band"])
                self.assertNotIn("private details", json.dumps(result))

    def test_gps_bad_timing(self):
        result = gps_pair(fix(), fix(), timing=(5, 5))
        self.assertEqual(result["status"], "partial")

    def test_motion_detects_device_acceleration(self):
        result = motion_sample([(i/10, 0, 0) for i in range(12)])
        self.assertEqual(result["status"], "estimated")
        self.assertEqual(result["movement"], "motion_observed")
        self.assertEqual(result["usable_frames"], 12)

    def test_motion_low_and_identical_frames(self):
        self.assertEqual(motion_sample([(i/100,0,0) for i in range(12)])["movement"], "low_motion_observed")
        self.assertEqual(motion_sample([(0,0,0)] * 12)["status"], "no_usable_data")
        self.assertEqual(motion_sample([(i/10,0,0) for i in range(8)])["status"], "no_usable_data")
        self.assertEqual(motion_sample([(float("nan"),0,0)]*12)["status"], "invalid_response")

    def test_motion_sensor_not_available_and_no_unbounded_scan(self):
        reader = Mock(return_value='{"sensors":["gyroscope","microphone"]}')
        result = sensors.motion_context(reader=reader)
        self.assertEqual(result["status"], "unavailable")
        reader.assert_called_once_with("termux-sensor", "-l", timeout=5)
        reader = Mock(side_effect=['{"sensors":["Linear Acceleration Sensor"]}', frames([(i/10,0,0) for i in range(12)])])
        sensors.motion_context(reader=reader)
        reader.assert_called_with("termux-sensor", "-s", "Linear Acceleration Sensor", "-d", "500", "-n", "12", timeout=15)

    def test_actual_handset_linear_underscore_name(self):
        name = "linear_acceleration"
        raw = "\n".join(json.dumps({name: {"values": [i / 10, 0, 0]}}) for i in range(12))
        reader = Mock(side_effect=[json.dumps({"sensors": ["icm4x6xx Accelerometer Non-wakeup", name]}), raw])
        result = sensors.motion_context(reader=reader)
        self.assertEqual(result["status"], "estimated")
        self.assertEqual(result["source"], "device_linear_acceleration")
        reader.assert_called_with("termux-sensor", "-s", name, "-d", "500", "-n", "12", timeout=15)

    def test_accelerometer_fallback_does_not_treat_gravity_as_motion(self):
        name = "icm4x6xx Accelerometer Non-wakeup"
        def read(vectors):
            raw = "\n".join(json.dumps({name: {"values": v}}) for v in vectors)
            return sensors.motion_context(reader=Mock(side_effect=[json.dumps({"sensors": [name]}), raw]))
        quiet = read([[0, 0, 9.8 + i / 100] for i in range(12)])
        self.assertEqual(quiet["source"], "device_accelerometer")
        self.assertEqual(quiet["movement"], "inconclusive")
        active = read([[0, 0, 9.8 + i / 4] for i in range(12)])
        self.assertEqual(active["movement"], "motion_observed")

    def test_gps_specific_reason_codes_no_raw_error(self):
        for raw, reason in [
            ('{"API_ERROR":"SecurityException private data"}', "permission_or_security_error"),
            ('{"API_ERROR":"Failed to get location"}', "no_fix_returned"),
            (fix(accuracy=120), "accuracy_over_100_m"),
            (fix(age=6500), "fix_too_old"),
            ('{"provider":"gps","accuracy":1}', "fix_age_missing_or_invalid"),
        ]:
            result = sensors.gps_context(reader=Mock(return_value=raw))
            self.assertEqual(result["reason"], reason)
            self.assertNotIn("private data", json.dumps(result))

    def test_motion_timeout_attempts_bounded_cleanup(self):
        reader = Mock(side_effect=['{"sensors":["Linear Acceleration"]}', sensors.SensorFailure("timeout"), ""])
        result = sensors.motion_context(reader=reader)
        self.assertEqual(result["status"], "timeout")
        reader.assert_called_with("termux-sensor", "-c", timeout=3)

    def test_cellular_counts_only(self):
        rows = [{"type":"lte","registered":True,"ci":998877,"mcc":111},
                {"type":"nr","registered":False,"nci":112233,"longitude":1234},
                {"type":"other","registered":False}, {"type":"lte","registered":"true"}]
        result = sensors.cellular_context(reader=Mock(return_value=json.dumps(rows)))
        self.assertEqual(result["registered_records"], 1)
        self.assertEqual(result["neighbour_records"], 1)
        self.assertEqual(result["radio_types"], {"lte":1,"nr":1})
        self.assertEqual(result["freshness"], "unknown")
        for sensitive in ("998877", "112233", "1234", "mcc", "longitude"):
            self.assertNotIn(sensitive, json.dumps(result))

    def test_empty_cells_are_unknown_not_zero(self):
        result = sensors.cellular_context(reader=Mock(return_value="[]"))
        self.assertEqual(result["status"], "no_usable_data")
        self.assertIsNone(result["registered_records"])

    def test_ble_valid_and_invalid_import(self):
        report = {"schema_version":1,"mode":"aggregate_sensor_feasibility","identifiers_retained":False,
                  "wifi":{"status":"not_run","cached_access_points":None,"fresh_access_points":None},
                  "ble":{"status":"completed","advertisement_events":0,"window_seconds":10}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"report.json"
            path.write_text(json.dumps(report))
            result = sensors.ble_context(path)
            self.assertEqual(result["status"], "imported")
            self.assertEqual(result["advertisement_events"], 0)
            self.assertEqual(result["freshness"], "unverified")
            analysis = sensors.analyse({"ble":result})
            self.assertEqual(analysis["current_check_sources"], [])
            self.assertEqual(analysis["imported_sources"], ["ble"])
            report["ble"]["device_address"] = "private"
            path.write_text(json.dumps(report))
            self.assertEqual(sensors.ble_context(path)["status"], "invalid_report")
        self.assertEqual(sensors.ble_context()["status"], "requires_companion")

    def test_ble_canceled_not_zero(self):
        report = {"schema_version":1,"mode":"aggregate_sensor_feasibility","identifiers_retained":False,
                  "wifi":{"status":"not_run","cached_access_points":None,"fresh_access_points":None},
                  "ble":{"status":"canceled","advertisement_events":None,"window_seconds":None}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"report.json"
            path.write_text(json.dumps(report))
            result = sensors.ble_context(path)
            self.assertEqual(result["status"], "canceled")
            self.assertIsNone(result["advertisement_events"])

    def test_wifi_result_no_addresses(self):
        with patch("saaya.sensors.wifi.sample", return_value=(100, {"private1","private2"})):
            result = sensors.wifi_context()
        self.assertEqual(result["fresh_access_points"], 2)
        self.assertNotIn("private", json.dumps(result))
        with patch("saaya.sensors.wifi.sample", side_effect=wifi.NoResults("irrelevant")):
            result = sensors.wifi_context()
        self.assertIsNone(result["fresh_access_points"])

    def test_context_never_treats_motion_as_following(self):
        readings = {"gps":{"status":"estimated","movement":"displacement_observed"},
                    "motion":{"status":"estimated","movement":"low_motion_observed"}}
        self.assertEqual(sensors.analyse(readings)["movement_context"], "device_displacement_observed")
        readings["gps"]["movement"] = "no_resolved_displacement"
        self.assertEqual(sensors.analyse(readings)["movement_context"], "low_motion_context")
        readings["motion"]["movement"] = "motion_observed"
        self.assertEqual(sensors.analyse(readings)["movement_context"], "device_motion_observed")
        self.assertEqual(sensors.analyse({})["movement_context"], "inconclusive")

    def test_explicit_consent_and_selection(self):
        with patch("saaya.sensors.collect") as collect, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                main(["sensors"])
            collect.assert_not_called()
            with self.assertRaises(SystemExit):
                main(["sensors", "--demo", "--yes"])
            collect.assert_not_called()
        with patch("saaya.sensors.wifi_context") as wifi_read, patch("saaya.sensors.gps_context") as gps_read:
            result = sensors.collect(selected=["ble"])
            wifi_read.assert_not_called()
            gps_read.assert_not_called()
            self.assertEqual(set(result["readings"]), {"ble"})
            self.assertFalse(result["stored"])

    def test_demo_and_terminal_render(self):
        with patch("saaya.sensors.capture") as capture, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["sensors","--demo","--json"]), 0)
            capture.assert_not_called()
            self.assertEqual(json.loads(out.getvalue())["mode"], "synthetic_demo")
        for width in (24, 36, 54, 76):
            rendered = sensors.render(sensors.demo(), Theme(width=width))
            self.assertTrue(all(len(line) <= width for line in rendered.splitlines()))
            self.assertIn("SYNTHETIC", rendered)

    def test_dashboard_opt_in_cancel(self):
        with tempfile.TemporaryDirectory() as tmp, patch("saaya.sensors.collect") as collect:
            store = SessionStore(Path(tmp)/"db")
            run_dashboard(store, read=Mock(side_effect=["m","n","q"]), write=lambda _: None)
            self.assertEqual(store.history(), [])
            collect.assert_not_called()

    def test_capture_bounded_and_suppresses_stderr(self):
        import sys
        with patch("saaya.sensors.shutil.which", return_value=sys.executable):
            self.assertEqual(sensors.capture("test", "-c", "print('ok')").strip(), "ok")
            with self.assertRaises(sensors.SensorFailure) as err:
                sensors.capture("test", "-c", "import time; time.sleep(2)", timeout=0.01)
            self.assertEqual(err.exception.status, "timeout")
            with self.assertRaises(sensors.SensorFailure) as err:
                sensors.capture("test", "-c", "print('x'*300000)")
            self.assertEqual(err.exception.status, "invalid_response")
