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


def gps_error_reason(payload):
    """Map errors to fixed diagnostics without forwarding Android text."""
    detail = payload.get("API_ERROR", payload.get("error"))
    if not isinstance(detail, str):
        return "android_api_error"
    message = detail.casefold()
    if any(word in message for word in ("securityexception", "permission", "not authorized")):
        return "permission_or_security_error"
    if any(word in message for word in ("disabled", "not enabled")):
        return "location_or_provider_disabled"
    if any(word in message for word in ("failed to get location", "no location", "no fix")):
        return "no_fix_returned"
    if "timeout" in message or "timed out" in message:
        return "location_timeout"
    return "android_api_error"


def gps_quality(*, which=None, run=None):
    """Explicit one-shot own-device GPS query. Return only a coarse accuracy band."""
    which = shutil.which if which is None else which
    run = subprocess.run if run is None else run
    result = {"source": "own_device_gps", "status": "unavailable", "accuracy_band": None,
              "coordinates_retained": False, "stored": False, "reason": None,
              "limitation": "Accuracy is an OS estimate, not verified position or safety."}
    command = which("termux-location")
    if not command:
        result["reason"] = "helper_not_found"
        return result
    try:
        response = run([command, "-p", "gps", "-r", "once"], capture_output=True,
                       text=True, timeout=30, check=False)
        if response.returncode != 0 or len(response.stdout) > 8192:
            result.update(status="error", reason="helper_failed" if response.returncode else "response_too_large")
            return result
        payload = json.loads(response.stdout)
        if not isinstance(payload, dict):
            result.update(status="error", reason="invalid_response")
            return result
        if "API_ERROR" in payload or "error" in payload:
            result.update(status="error", reason=gps_error_reason(payload))
            return result
        accuracy = payload.get("accuracy")
        if payload.get("provider") != "gps":
            result.update(status="insufficient_quality_data", reason="provider_not_gps_or_missing")
            return result
        if type(accuracy) not in (int, float) or not 0 < accuracy < 1_000_000 or not math.isfinite(accuracy):
            result.update(status="insufficient_quality_data", reason="accuracy_missing_or_invalid")
            return result
        result["status"] = "estimated"
        result["accuracy_band"] = "up_to_25_m" if accuracy <= 25 else "25_to_100_m" if accuracy <= 100 else "over_100_m"
    except subprocess.TimeoutExpired:
        result.update(status="timeout", reason="helper_timeout")
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, RecursionError):
        result.update(status="error", reason="helper_or_response_error")
    return result
