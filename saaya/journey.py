"""Optional self-reported journey context and one-shot GPS quality check.

No coordinates, route histories or third-party identifiers are recorded.
"""
import json
import math
import shutil
import subprocess

MODES = ("walking", "cycling", "driving", "public_transport", "stationary", "other", "unknown")
MAX_DURATION_MIN = 1440
MAX_DISTANCE_M = 1_000_000


class JourneyError(ValueError):
    """Invalid user-owned journey context."""


def context(mode, duration_minutes=None, distance_m=None):
    if not isinstance(mode, str) or mode not in MODES:
        raise JourneyError("Unknown travel mode")
    for value, limit, name in ((duration_minutes, MAX_DURATION_MIN, "duration"),
                               (distance_m, MAX_DISTANCE_M, "distance")):
        if value is not None and (type(value) is not int or not 0 <= value <= limit):
            raise JourneyError(f"Invalid {name}; expected integer between 0 and {limit}")
    return {"source": "self_reported", "mode": mode, "duration_minutes": duration_minutes,
            "distance_m": distance_m}


def gps_quality(*, which=None, run=None):
    """Explicit one-shot own-device GPS query. Return only a coarse accuracy band."""
    which = shutil.which if which is None else which
    run = subprocess.run if run is None else run
    result = {"source": "own_device_gps", "status": "unavailable", "accuracy_band": None,
              "coordinates_retained": False, "stored": False,
              "limitation": "Accuracy is an OS estimate, not verified position or safety."}
    command = which("termux-location")
    if not command:
        return result
    try:
        response = run([command, "-p", "gps", "-r", "once"], capture_output=True,
                       text=True, timeout=30, check=False)
        if response.returncode != 0 or len(response.stdout) > 8192:
            result["status"] = "error"
            return result
        payload = json.loads(response.stdout)
        if not isinstance(payload, dict) or "error" in payload:
            result["status"] = "error"
            return result
        accuracy = payload.get("accuracy")
        if payload.get("provider") != "gps" or type(accuracy) not in (int, float) or not 0 < accuracy < 1_000_000 or not math.isfinite(accuracy):
            result["status"] = "insufficient_quality_data"
            return result
        result["status"] = "estimated"
        result["accuracy_band"] = "up_to_25_m" if accuracy <= 25 else "25_to_100_m" if accuracy <= 100 else "over_100_m"
    except subprocess.TimeoutExpired:
        result["status"] = "timeout"
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, RecursionError):
        result["status"] = "error"
    return result
