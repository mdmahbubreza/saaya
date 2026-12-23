"""Synthetic aggregate scenarios; never saved to a real session database."""

from .analysis import summarize

SCENARIOS = ("mixed", "stale", "empty", "failed", "repeat")


def _snapshot(wifi, ble):
    if wifi is None:
        wifi_data = {"status": "unavailable", "cached_access_points": None, "fresh_access_points": None}
    else:
        wifi_data = {"status": "completed", "cached_access_points": wifi[0], "fresh_access_points": wifi[1]}
    if ble is None:
        ble_data = {"status": "permission_denied", "advertisement_events": None, "window_seconds": None}
    else:
        ble_data = {"status": "completed", "advertisement_events": ble, "window_seconds": 10}
    return {"schema_version": 1, "mode": "aggregate_sensor_feasibility", "identifiers_retained": False,
            "wifi": wifi_data, "ble": ble_data}


def simulate(scenario):
    fixtures = {
        "mixed": [_snapshot((12, 8), 36), _snapshot((20, 15), 92), _snapshot((8, 3), None)],
        "stale": [_snapshot((12, 0), 10), _snapshot((9, 0), 20)],
        "empty": [_snapshot((0, 0), 0)],
        "failed": [_snapshot(None, None)],
        "repeat": [_snapshot((4, 2), 7), _snapshot((4, 2), 7)],
    }
    return {"source": "synthetic", "scenario": scenario, "analysis": summarize(fixtures[scenario])}
