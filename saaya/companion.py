"""Strict, bounded importer for user-exported Android diagnostics."""

import json
import os
import stat

MAX_REPORT_BYTES = 8192
FEATURES = frozenset({"wifi", "bluetooth", "ble", "gps"})
PERMISSIONS = frozenset({"wifi_state", "bluetooth_scan", "fine_location", "notifications"})
STATES = frozenset({"granted", "not_granted", "not_applicable"})
FIELDS = frozenset({"schema_version", "mode", "android_api", "sensor_data_collected", "features", "permissions"})


class ReportError(ValueError):
    """Invalid or unsupported companion report."""


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReportError("Duplicate JSON field")
        result[key] = value
    return result


def parse_document(data):
    if not isinstance(data, (str, bytes)):
        raise ReportError("Invalid report data")
    if len(data) > MAX_REPORT_BYTES:
        raise ReportError("Report exceeds size limit")
    try:
        if isinstance(data, bytes):
            data = data.decode("utf-8")
        return json.loads(data, object_pairs_hook=_unique_fields)
    except ReportError:
        raise
    except (ValueError, TypeError, RecursionError):
        raise ReportError("Invalid report JSON") from None


def read_document(path):
    """Avoid waiting indefinitely on a FIFO or reading a device as a report."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ReportError("A regular report file is required")
            raw = stream.read(MAX_REPORT_BYTES + 1)
        return parse_document(raw)
    except (OSError, UnicodeError):
        raise ReportError("Cannot read UTF-8 report file") from None


def load_report(path: str) -> dict:
    report = read_document(path)
    if not isinstance(report, dict) or report.keys() != FIELDS:
        raise ReportError("Unexpected report fields")
    if type(report["schema_version"]) is not int or report["schema_version"] != 1:
        raise ReportError("Unsupported schema version")
    if report["mode"] != "android_capabilities" or report["sensor_data_collected"] is not False:
        raise ReportError("Not a capability-only report")
    api = report["android_api"]
    if type(api) is not int or not 23 <= api <= 1000:
        raise ReportError("Invalid Android API level")
    features = report["features"]
    if not isinstance(features, dict) or features.keys() != FEATURES or any(type(v) is not bool for v in features.values()):
        raise ReportError("Invalid feature flags")
    permissions = report["permissions"]
    if not isinstance(permissions, dict) or permissions.keys() != PERMISSIONS or any(not isinstance(v, str) or v not in STATES for v in permissions.values()):
        raise ReportError("Invalid permission states")
    for key, minimum in {"bluetooth_scan": 31, "notifications": 33}.items():
        if (permissions[key] == "not_applicable") != (api < minimum):
            raise ReportError("Permission state does not match Android API level")
    if any(permissions[k] == "not_applicable" for k in ("wifi_state", "fine_location")):
        raise ReportError("Invalid permission applicability")
    return report
