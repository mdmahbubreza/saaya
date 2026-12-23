"""Strict import of aggregate-only, user-exported sensor feasibility results."""

from .companion import ReportError, read_document

STATUSES = {"not_run", "completed", "unavailable", "permission_denied", "error", "canceled"}
MAX_COUNT = 100_000


def _count(value):
    return type(value) is int and 0 <= value <= MAX_COUNT


def load_feasibility(path: str) -> dict:
    return validate_feasibility(read_document(path))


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
