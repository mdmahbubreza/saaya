"""Offline evaluation of explicit handset trials. No sensor calls or saved sessions."""

import json

from .analysis import summarize
from .companion import ReportError, load_report
from .feasibility import load_feasibility
from .sessions import MAX_SNAPSHOTS


def battery_result(readings):
    """Compare equal-duration, unplugged baseline and test windows."""
    minutes, before, after, test_before, test_after = readings
    if type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ReportError("Use 1 to 1440 minutes per trial")
    if any(type(p) is not int or not 0 <= p <= 100 for p in readings[1:]):
        raise ReportError("Battery percentages must be integers from 0 through 100")
    if after > before or test_after > test_before:
        raise ReportError("Battery level increased. Repeat both trials unplugged.")
    baseline, test = before - after, test_before - test_after
    return {
        "minutes_per_window": minutes,
        "baseline_drop_pp": baseline,
        "test_drop_pp": test,
        "difference_pp": test - baseline,
        "limitation": "User readings in percentage points. Whole-phone load and rounding affect both trials."
    }


def evaluate(paths, capabilities=None, battery=None):
    if not 1 <= len(paths) <= MAX_SNAPSHOTS:
        raise ReportError(f"Supply 1 to {MAX_SNAPSHOTS} aggregate reports")
    # Validate separately. Never assume two files describe the same phone or time.
    setup = load_report(capabilities) if capabilities else None
    records = [load_feasibility(path) for path in paths]
    summary = summarize(records)
    issues = list(summary["notices"])
    for name in ("wifi", "ble"):
        statuses = summary[name]["statuses"]
        for state, hint in (
            ("permission_denied", "Check Android permissions on the source phone."),
            ("unavailable", "Check radio availability and settings."),
            ("error", "Review the original test before retrying."),
            ("not_run", "The report has no result for this test."),
            ("canceled", "Keep the test in the foreground until completion."),
        ):
            if statuses.get(state):
                issues.append(f"{name.upper()} {state} ({statuses[state]}). {hint}")
    seen = {json.dumps(r, sort_keys=True) for r in records}
    if len(seen) < len(records):
        issues.append("Review identical files before treating trials as independent.")
    return {
        "schema_version": 1,
        "source": "user_supplied_unverified",
        "capabilities": None if setup is None else {
            "android_api": setup["android_api"], "features": setup["features"]},
        "reports": len(records),
        "both_tests_completed": sum(
            all(r[name]["status"] == "completed" for name in ("wifi", "ble"))
            for r in records),
        "repeated_contents": len(records) - len(seen),
        "wifi_statuses": summary["wifi"]["statuses"],
        "ble_statuses": summary["ble"]["statuses"],
        "review": issues,
        "battery": battery_result(battery) if battery is not None else None,
        "limitation": "Equal results can occur in separate tests. Completion only describes test execution. No inference about following or safety."
    }
