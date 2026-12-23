"""Conservative summaries of aggregate snapshots, never person or risk inference."""

from collections import Counter
from statistics import median

from .feasibility import validate_feasibility


def _summary(values):
    return None if not values else {"min": min(values), "median": median(values), "max": max(values)}


def summarize(reports):
    reports = [validate_feasibility(report) for report in reports]
    wifi = [r["wifi"] for r in reports]
    ble = [r["ble"] for r in reports]
    completed_wifi = [r for r in wifi if r["status"] == "completed"]
    completed_ble = [r for r in ble if r["status"] == "completed"]
    notices = []
    if not reports:
        notices.append("No snapshots imported.")
    if len(completed_wifi) != len(reports) or len(completed_ble) != len(reports):
        notices.append("Some tests were not completed; missing results are not zero observations.")
    if any(r["cached_access_points"] > 0 and r["fresh_access_points"] == 0 for r in completed_wifi):
        notices.append("At least one nonempty Wi-Fi cache contains no results within the 60-second freshness window.")
    if any(r["cached_access_points"] == 0 for r in completed_wifi):
        notices.append("At least one Wi-Fi cache was empty; coverage is unknown.")
    if any(r["advertisement_events"] == 0 for r in completed_ble):
        notices.append("At least one BLE test reported no events; coverage is unknown.")
    if any(r == previous for r, previous in zip(reports[1:], reports[:-1])):
        notices.append("Identical consecutive snapshots may be repeated imports or separate tests; independence is unknown.")
    return {
        "snapshot_count": len(reports),
        "wifi": {"statuses": dict(Counter(r["status"] for r in wifi)),
                 "cached_counts": _summary([r["cached_access_points"] for r in completed_wifi]),
                 "fresh_counts": _summary([r["fresh_access_points"] for r in completed_wifi])},
        "ble": {"statuses": dict(Counter(r["status"] for r in ble)),
                "event_counts": _summary([r["advertisement_events"] for r in completed_ble])},
        "notices": notices,
        "limitation": "Aggregate context only. Imported snapshots are unverified and may overlap. Events are not distinct devices. No safety or following conclusion can be drawn."
    }
