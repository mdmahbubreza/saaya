"""Explicit, privacy-minimized JSON or CSV summary exports."""
import csv
import io
import json
import os
from pathlib import Path

from .walk import LIMITATION, validate_summary


def export_document(report, include_bookkeeping=False):
    # Only summaries and optional self-reported context. No individual radio observations.
    result = {"schema_version": 1, "mode": "saaya_session_summary",
              "journey": report["journey"], "analysis": report["analysis"]}
    if "walk" in report:
        result["walk"] = validate_summary(report["walk"])
        result["walk_limitation"] = LIMITATION
    if include_bookkeeping:
        result["session"] = report["session"]
    return result


def _csv_content(doc):
    row = {"schema_version": doc["schema_version"], "mode": doc["mode"]}
    session = doc.get("session")
    if session is not None:
        row.update({"session_id": session["id"], "session_created_at_utc": session["created_at"],
                    "session_closed_at_utc": session["closed_at"]})
    journey = doc["journey"] or {}
    for key in ("source", "mode", "duration_minutes", "distance_m"):
        row["journey_" + key] = journey.get(key)
    if "walk" in doc:
        for key in sorted(doc["walk"]):
            row["walk_" + key] = doc["walk"][key]
        row["walk_limitation"] = doc["walk_limitation"]
    a = doc["analysis"]
    row["snapshot_count"] = a["snapshot_count"]
    for sensor, fields in (("wifi", ("cached_counts", "fresh_counts")), ("ble", ("event_counts",))):
        for status in ("completed", "not_run", "unavailable", "permission_denied", "error", "canceled"):
            row[f"{sensor}_{status}"] = a[sensor]["statuses"].get(status, 0)
        for field in fields:
            values = a[sensor][field] or {}
            for metric in ("min", "median", "max"):
                row[f"{sensor}_{field}_{metric}"] = values.get(metric)
    row["notices"] = " | ".join(a["notices"])
    row["limitation"] = a["limitation"]
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(row))
    writer.writeheader()
    # Protect spreadsheet readers even if bookkeeping fields in SQLite were edited.
    for key, value in row.items():
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            row[key] = "'" + value
    writer.writerow(row)
    return output.getvalue()


def write_export(path, report, format, *, include_bookkeeping=False):
    doc = export_document(report, include_bookkeeping)
    if format == "json":
        content = json.dumps(doc, indent=2) + "\n"
    elif format == "csv":
        content = _csv_content(doc)
    else:
        raise ValueError("Unknown export format")
    target = Path(path).expanduser()
    # Never replace an existing file, including symlinks. Parent must exist.
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
        stream.write(content)
    return target
