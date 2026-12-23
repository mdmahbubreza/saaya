"""Strict import of aggregate-only, user-exported sensor feasibility results."""

import json
from pathlib import Path

from .companion import MAX_REPORT_BYTES, ReportError, _unique_fields

STATUSES = {"not_run", "completed", "unavailable", "permission_denied", "error", "canceled"}
MAX_COUNT = 100_000


def _count(value):
    return type(value) is int and 0 <= value <= MAX_COUNT


def load_feasibility(path: str) -> dict:
    try:
        with Path(path).open("rb") as source:
            raw = source.read(MAX_REPORT_BYTES + 1)
        if len(raw) > MAX_REPORT_BYTES:
            raise ReportError("Report exceeds size limit")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ReportError("Cannot read valid feasibility JSON") from exc

    return validate_feasibility(data)


def validate_feasibility(data) -> dict:
    """Validate both imported and internally generated aggregate reports."""
    if not isinstance(data, dict) or data.keys() != {"schema_version", "mode", "identifiers_retained", "wifi", "ble"}:
        raise ReportError("Unexpected feasibility fields")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1 or data["mode"] != "aggregate_sensor_feasibility" or data["identifiers_retained"] is not False:
        raise ReportError("Not a supported aggregate report")
    for name, fields in (("wifi", {"status", "cached_access_points", "fresh_access_points"}),
                         ("ble", {"status", "advertisement_events", "window_seconds"})):
        sensor = data[name]
        if not isinstance(sensor, dict) or sensor.keys() != fields:
            raise ReportError("Unexpected sensor fields")
        status = sensor["status"]
        if not isinstance(status, str) or status not in STATUSES:
            raise ReportError("Invalid sensor status")
        if status != "completed":
            if any(sensor[field] is not None for field in fields - {"status"}):
                raise ReportError("Incomplete sensor test cannot contain results")
        elif name == "wifi":
            total, fresh = sensor["cached_access_points"], sensor["fresh_access_points"]
            if not _count(total) or not _count(fresh) or fresh > total:
                raise ReportError("Invalid Wi-Fi counts")
        else:
            if not _count(sensor["advertisement_events"]) or type(sensor["window_seconds"]) is not int or sensor["window_seconds"] != 10:
                raise ReportError("Invalid BLE test results")
    return data
