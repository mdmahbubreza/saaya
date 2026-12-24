"""Explicit, bounded sensor context checks; no raw readings leave this module.

No radio observations are correlated with people, trajectories or one another.
Only device-motion estimates are combined; unavailable data never means zero.
"""
import json
import math
import os
import re
import statistics
import secrets
import selectors
import shutil
import signal
import subprocess
import time

from . import wifi
from .companion import ReportError, _unique_fields
from .feasibility import load_feasibility
from .journey import gps_error_reason

SENSORS = ("wifi", "gps", "motion", "cellular", "ble")
MAX_BYTES = 256 * 1024
MOTION_FRAMES = 12
MOTION_DELAY_MS = 500
GPS_PAUSE = 5
LIMITATION = ("Sequential, limited observations only. No result establishes a person's identity, "
              "following, intent or safety. No danger score is calculated.")


class SensorFailure(Exception):
    def __init__(self, status, reason=None):
        self.status = status
        self.reason = reason


def capture(command, *args, timeout=10):
    """Use only fixed helper arguments, bounded stdout, and discard stderr."""
    path = shutil.which(command)
    if not path:
        raise SensorFailure("unavailable")
    deadline = time.monotonic() + timeout
    buffer = bytearray()
    try:
        with subprocess.Popen([path, *args], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              start_new_session=True) as proc:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(proc.stdout, selectors.EVENT_READ)
                    while True:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0 or not selector.select(remaining):
                            raise SensorFailure("timeout")
                        chunk = os.read(proc.stdout.fileno(), 8192)
                        if not chunk:
                            break
                        buffer.extend(chunk)
                        if len(buffer) > MAX_BYTES:
                            raise SensorFailure("invalid_response")
                if proc.wait(timeout=max(0, deadline - time.monotonic())):
                    raise SensorFailure("error")
            finally:
                if proc.returncode is None:
                    # Allow a wrapper's interrupt cleanup before forcibly stopping it.
                    try:
                        os.killpg(proc.pid, signal.SIGTERM)
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    except ProcessLookupError:
                        pass
    except subprocess.TimeoutExpired:
        raise SensorFailure("timeout") from None
    except (OSError, subprocess.SubprocessError):
        raise SensorFailure("error") from None
    try:
        return buffer.decode("utf-8")
    except UnicodeError:
        raise SensorFailure("invalid_response") from None


def decode(raw):
    try:
        result = json.loads(raw, object_pairs_hook=_unique_fields)
    except (ValueError, TypeError, RecursionError):
        raise SensorFailure("invalid_response") from None
    if isinstance(result, dict) and ("API_ERROR" in result or "error" in result):
        raise SensorFailure("error")
    return result


def number(value, lower, upper):
    return type(value) in (int, float) and lower <= value <= upper


def wifi_context():
    result = {"source": "android_wifi_cache", "status": "unavailable", "fresh_access_points": None}
    try:
        _, tokens = wifi.sample(secrets.token_bytes(32))
        result.update(status="observed", fresh_access_points=len(tokens))
    except wifi.NoResults:
        result["status"] = "no_usable_data"
    except wifi.Unavailable:
        pass
    return result


def _fix(raw):
    try:
        data = json.loads(raw, object_pairs_hook=_unique_fields)
    except (ValueError, TypeError, RecursionError):
        raise SensorFailure("invalid_response", "invalid_response") from None
    if not isinstance(data, dict):
        raise SensorFailure("invalid_response", "invalid_response")
    if "API_ERROR" in data or "error" in data:
        raise SensorFailure("error", gps_error_reason(data))
    if data.get("provider") != "gps":
        raise SensorFailure("no_usable_data", "provider_not_gps_or_missing")
    accuracy, age = data.get("accuracy"), data.get("elapsedMs")
    lat, lon = data.get("latitude"), data.get("longitude")
    if not number(accuracy, 0.01, 1_000_000):
        raise SensorFailure("no_usable_data", "accuracy_missing_or_invalid")
    if accuracy > 100:
        raise SensorFailure("no_usable_data", "accuracy_over_100_m")
    if not number(age, 0, 10**12):
        raise SensorFailure("no_usable_data", "fix_age_missing_or_invalid")
    if age > 5000:
        raise SensorFailure("no_usable_data", "fix_too_old")
    if not number(lat, -90, 90) or not number(lon, -180, 180):
        raise SensorFailure("no_usable_data", "coordinates_missing_or_invalid")
    return lat, lon, accuracy, age


def _distance(a, b):
    """Great-circle displacement of two own-device fixes (not route distance)."""
    lat1, lon1 = map(math.radians, a[:2])
    lat2, lon2 = map(math.radians, b[:2])
    h = math.sin((lat2 - lat1) / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2)**2
    return 2 * 6_371_000 * math.asin(math.sqrt(min(1, max(0, h))))


def gps_context(*, reader=None, sleep=None, clock=None):
    reader = capture if reader is None else reader
    sleep = time.sleep if sleep is None else sleep
    clock = time.monotonic if clock is None else clock
    result = {"source": "own_device_gps", "status": "unavailable", "accuracy_band": None,
              "movement": "unknown", "displacement_band": None, "reason": None}
    try:
        first = _fix(reader("termux-location", "-p", "gps", "-r", "once", timeout=32))
        t1 = clock() - first[3] / 1000
        result.update(status="partial", accuracy_band="up_to_25_m" if first[2] <= 25 else "25_to_100_m")
        sleep(GPS_PAUSE)
        second = _fix(reader("termux-location", "-p", "gps", "-r", "once", timeout=32))
        t2 = clock() - second[3] / 1000
        if not 1 <= t2 - t1 <= 60:
            raise SensorFailure("no_usable_data", "invalid_fix_timing")
        result["accuracy_band"] = "up_to_25_m" if max(first[2], second[2]) <= 25 else "25_to_100_m"
        distance = _distance(first, second)
        # Conservative heuristic; uncertainty radii are not hard error bounds.
        if distance > 2 * (first[2] + second[2]) + 5:
            result.update(movement="displacement_observed",
                          displacement_band="under_100_m" if distance < 100 else
                          "100_to_500_m" if distance <= 500 else "over_500_m")
        else:
            result["movement"] = "no_resolved_displacement"
        result["status"] = "estimated"
    except SensorFailure as exc:
        result["reason"] = exc.reason or exc.status
        if result["status"] == "partial":
            result["second_fix_status"] = exc.status
        else:
            result["status"] = exc.status
    return result


def _frames(raw):
    """Termux emits consecutive pretty-printed JSON objects, not a JSON array."""
    decoder = json.JSONDecoder(object_pairs_hook=_unique_fields)
    frames = []
    i = 0
    try:
        while i < len(raw):
            while i < len(raw) and raw[i].isspace():
                i += 1
            if i == len(raw):
                break
            frame, i = decoder.raw_decode(raw, i)
            frames.append(frame)
            if len(frames) > MOTION_FRAMES:
                raise SensorFailure("invalid_response")
    except (ValueError, TypeError, RecursionError):
        raise SensorFailure("invalid_response") from None
    return frames


def _motion_sensor(names):
    """Prefer linear acceleration, including vendor underscore/hyphen aliases."""
    candidates = []
    for name in names:
        if (not isinstance(name, str) or not 1 <= len(name) <= 160
                or not all(c.isprintable() for c in name) or "," in name
                or name.startswith("-")):
            continue
        normalized = " ".join(re.split(r"[\s_-]+", name.casefold()))
        if "uncalibrated" in normalized:
            continue
        if re.search(r"\blinear acceleration\b", normalized):
            candidates.append((0, len(name), name, "device_linear_acceleration"))
        elif re.search(r"\baccelerometer\b", normalized):
            candidates.append((1, len(name), name, "device_accelerometer"))
    if not candidates:
        return None
    _, _, name, source = min(candidates)
    return name, source


def motion_context(*, reader=None):
    reader = capture if reader is None else reader
    result = {"source": "device_linear_acceleration", "status": "unavailable",
              "movement": "unknown", "usable_frames": None}
    try:
        listed = decode(reader("termux-sensor", "-l", timeout=5))
        if not isinstance(listed, dict) or not isinstance(listed.get("sensors"), list):
            raise SensorFailure("invalid_response")
        selected = _motion_sensor(listed["sensors"])
        if selected is None:
            raise SensorFailure("unavailable", "no_supported_motion_sensor")
        sensor_name, result["source"] = selected
        try:
            raw = reader("termux-sensor", "-s", sensor_name, "-d", str(MOTION_DELAY_MS),
                         "-n", str(MOTION_FRAMES), timeout=15)
        except (SensorFailure, KeyboardInterrupt):
            # A timed out Android-side service may outlive its client wrapper.
            # The caller was warned not to run concurrent sensor sessions.
            try:
                reader("termux-sensor", "-c", timeout=3)
            except (SensorFailure, KeyboardInterrupt):
                pass
            raise
        frames = _frames(raw)
        vectors = []
        for frame in frames:
            if not isinstance(frame, dict):
                raise SensorFailure("invalid_response")
            if not frame:
                continue
            if len(frame) != 1:
                raise SensorFailure("invalid_response")
            name, entry = next(iter(frame.items()))
            if name.casefold() != sensor_name.casefold() or not isinstance(entry, dict):
                raise SensorFailure("invalid_response")
            values = entry.get("values")
            if not isinstance(values, list) or len(values) != 3 or not all(number(v, -100, 100) for v in values):
                raise SensorFailure("invalid_response")
            vectors.append(tuple(values))
        result["usable_frames"] = len(vectors)
        # The helper reports snapshots without sample timestamps; identical cached
        # snapshots cannot establish a real stationary state.
        if len(frames) != MOTION_FRAMES or len(vectors) < 8 or len(set(vectors)) < 3:
            raise SensorFailure("no_usable_data")
        magnitudes = [math.hypot(*v) for v in vectors]
        if result["source"] == "device_accelerometer":
            # Gravity-inclusive accelerometer: only report appreciable variation,
            # never infer stationary from a steady magnitude.
            center = statistics.median(magnitudes)
            high = sum(abs(v - center) >= 0.5 for v in magnitudes)
            result["movement"] = "motion_observed" if high >= 3 else "inconclusive"
        else:
            high = sum(v >= 0.5 for v in magnitudes)
            if high >= 3:
                result["movement"] = "motion_observed"
            elif max(magnitudes) <= 0.2:
                result["movement"] = "low_motion_observed"
            else:
                result["movement"] = "inconclusive"
        result["status"] = "estimated"
    except SensorFailure as exc:
        result["status"] = exc.status
        result["reason"] = exc.reason or exc.status
    return result


def cellular_context(*, reader=None):
    reader = capture if reader is None else reader
    result = {"source": "android_cell_info", "status": "unavailable", "registered_records": None,
              "neighbour_records": None, "radio_types": None, "freshness": "unknown"}
    try:
        data = decode(reader("termux-telephony-cellinfo", timeout=10))
        if not isinstance(data, list) or len(data) > 2048:
            raise SensorFailure("invalid_response")
        known = {"gsm", "lte", "nr", "cdma", "wcdma", "tdscdma"}
        counts = {}
        registered = neighbours = 0
        for row in data:
            if not isinstance(row, dict):
                raise SensorFailure("invalid_response")
            kind = row.get("type")
            reg = row.get("registered")
            if not isinstance(kind, str) or kind not in known or type(reg) is not bool:
                continue
            counts[kind] = counts.get(kind, 0) + 1
            registered += int(reg)
            neighbours += int(not reg)
        if registered + neighbours == 0:
            raise SensorFailure("no_usable_data")
        result.update(status="observed", registered_records=registered,
                      neighbour_records=neighbours, radio_types=dict(sorted(counts.items())))
    except SensorFailure as exc:
        result["status"] = exc.status
    return result


def ble_context(report=None):
    result = {"source": "companion_report", "status": "requires_companion",
              "advertisement_events": None, "window_seconds": None,
              "freshness": "unverified"}
    if report is None:
        return result
    try:
        ble = load_feasibility(report)["ble"]
    except ReportError:
        result["status"] = "invalid_report"
        return result
    result.update(status="imported" if ble["status"] == "completed" else ble["status"],
                  advertisement_events=ble["advertisement_events"], window_seconds=ble["window_seconds"])
    return result


def analyse(readings):
    """Quality and own-device motion only. Imported BLE is not live coverage."""
    live = [name for name, row in readings.items()
            if name != "ble" and row["status"] in {"observed", "estimated"}]
    partial = [name for name, row in readings.items() if row["status"] == "partial"]
    missing = [name for name in SENSORS if name not in live and name not in partial
               and not (name == "ble" and readings.get(name, {}).get("status") == "imported")]
    gps = readings.get("gps", {}).get("movement")
    motion = readings.get("motion", {}).get("movement")
    if gps == "displacement_observed":
        movement = "device_displacement_observed"
        note = "Low phone acceleration can coexist with steady travel."
    elif motion == "motion_observed":
        movement = "device_motion_observed"
        note = "Phone handling or vibration may occur without a change of location."
    elif gps == "no_resolved_displacement" and motion == "low_motion_observed":
        movement = "low_motion_context"
        note = "Consistent with low movement, but stationary travel cannot be confirmed."
    else:
        movement = "inconclusive"
        note = "Missing, limited or inconclusive observations cannot establish movement."
    return {"current_check_sources": live, "partial_sources": partial,
            "imported_sources": ["ble"] if readings.get("ble", {}).get("status") == "imported" else [],
            "missing_or_unselected": missing, "movement_context": movement, "movement_note": note,
            "limitation": LIMITATION}


def collect(*, selected=SENSORS, ble_report=None, progress=None):
    readings = {}
    providers = {"wifi": wifi_context, "gps": gps_context, "motion": motion_context,
                 "cellular": cellular_context, "ble": lambda: ble_context(ble_report)}
    for name in SENSORS:
        if name not in selected:
            continue
        if progress:
            progress(name)
        readings[name] = providers[name]()
    return {"schema_version": 1, "mode": "foreground_sensor_context", "stored": False,
            "raw_data_retained": False, "readings": readings, "analysis": analyse(readings)}


def demo():
    readings = {
        "wifi": {"source": "android_wifi_cache", "status": "observed", "fresh_access_points": 8},
        "gps": {"source": "own_device_gps", "status": "estimated", "accuracy_band": "up_to_25_m",
                "movement": "no_resolved_displacement", "displacement_band": None},
        "motion": {"source": "device_linear_acceleration", "status": "estimated",
                   "movement": "motion_observed", "usable_frames": 12},
        "cellular": {"source": "android_cell_info", "status": "observed", "registered_records": 1,
                     "neighbour_records": 3, "radio_types": {"lte": 3, "nr": 1}, "freshness": "unknown"},
        "ble": ble_context(),
    }
    return {"schema_version": 1, "mode": "synthetic_demo", "stored": False, "raw_data_retained": False,
            "readings": readings, "analysis": analyse(readings)}


CONSENT = ("A foreground check reads Wi-Fi cache, two own-device GPS fixes, a short motion sample "
           "and cellular context when selected. Coordinates and radio identifiers may enter memory "
           "but are not displayed or saved. BLE is an optional imported report. "
           "Allow up to 2 minutes; Ctrl+C interrupts the local check. Do not use while moving unsafely.")


def render(report, theme):
    lines = [theme.title("Sensor context" if report["mode"] != "synthetic_demo" else "SYNTHETIC SENSOR DEMO")]
    if report["mode"] == "synthetic_demo":
        lines.append(theme.wrap("Synthetic observations only. No sensor access.", "warn"))
    for name, row in report["readings"].items():
        details = []
        for key, value in row.items():
            if key == "status" or value is None:
                continue
            label = key.replace("_", " ")
            if isinstance(value, dict):
                value = ", ".join(f"{k}: {v}" for k, v in value.items())
            details.append(f"{label}: {value.replace('_', ' ') if isinstance(value, str) else value}")
        lines.append(theme.status(name.upper(), row["status"], "; ".join(details) or "No usable reading."))
    a = report["analysis"]
    lines.extend([theme.section("Combined context"),
                  theme.wrap("Current checks: " + (", ".join(a["current_check_sources"]) or "none")),
                  theme.wrap("Partial sources: " + (", ".join(a["partial_sources"]) or "none")),
                  theme.wrap("Imported (unverified): " + (", ".join(a["imported_sources"]) or "none")),
                  theme.wrap("Missing or unselected: " + (", ".join(a["missing_or_unselected"]) or "none"), "warn"),
                  theme.wrap(a["movement_context"].replace("_", " ") + ". " + a["movement_note"]),
                  theme.wrap(a["limitation"], "warn"),
                  theme.wrap("Nothing saved.", "muted")])
    return "\n".join(lines)


def interactive(ui):
    ui.say(CONSENT, "warn")
    ui.say("Motion uses Termux's shared sensor service; stop other Termux sensor sessions first.")
    if ui.ask("Run a sensor context check? [y/N]: ").strip().lower() != "y":
        ui.say("Sensor check canceled.")
        return
    path = ui.ask("Optional BLE aggregate report path (blank to skip): ").strip()
    report = collect(ble_report=os.path.expanduser(path) if path else None,
                     progress=lambda name: ui.say("Checking " + name.upper() + "..."))
    ui.emit(render(report, ui.theme))
