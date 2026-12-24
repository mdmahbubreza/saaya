#!/bin/sh
# Build locally and exercise the actual console entry point in a clean venv.
set -eu
cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
python3 -m pip wheel --no-deps --no-build-isolation --no-index --wheel-dir "$scratch" .
python3 -m venv "$scratch/env"
cd "$scratch"
unset PYTHONPATH PYTHONHOME
export XDG_DATA_HOME="$scratch/data"
env/bin/python -m pip install --no-index --no-deps ./saaya-*.whl
cli=env/bin/saaya
"$cli" --version
"$cli" doctor --json > doctor.json
"$cli" sensors --demo --json > sensors.json
"$cli" sensors --demo > sensors.txt
"$cli" dashboard --demo mixed > preview.txt
"$cli" walk --demo > walk.txt
"$cli" --plain walk --demo > plain-walk.txt
"$cli" walk --help > walk-help.txt
"$cli" tracker-help > tracker.txt
"$cli" session start > start.json
sid=$(env/bin/python -c 'import json; print(json.load(open("start.json"))["session_id"])')
cat > trial.json <<'EOF'
{"schema_version":1,"mode":"aggregate_sensor_feasibility","identifiers_retained":false,
"wifi":{"status":"completed","cached_access_points":2,"fresh_access_points":1},
"ble":{"status":"canceled","advertisement_events":null,"window_seconds":null}}
EOF
"$cli" field-test trial.json > assessment.json
"$cli" session add "$sid" trial.json
"$cli" journey set "$sid" --mode walking --duration-minutes 20
"$cli" session finish "$sid"
"$cli" dashboard --once --session "$sid" > dashboard.txt
"$cli" export "$sid" summary.json --format json
"$cli" export "$sid" summary.csv --format csv
"$cli" session delete "$sid" --yes
"$cli" history > history.json
env/bin/python - <<'PY'
import csv, json
from pathlib import Path

def read(name):
    return json.loads(Path(name + ".json").read_text())

assert "--auto" in Path("walk-help.txt").read_text()
assert "SYNTHETIC WALK" in Path("walk.txt").read_text()
assert "REVIEW" in Path("walk.txt").read_text()
assert Path("walk.txt").read_bytes() == Path("plain-walk.txt").read_bytes()
for name in ("preview.txt", "walk.txt", "doctor.json"):
    assert b"\x1b" not in Path(name).read_bytes()
assert "Unknown tracker alerts" in Path("tracker.txt").read_text()
assert read("doctor")["sensor_data_collected"] is False
assert read("sensors")["mode"] == "synthetic_demo"
assert read("sensors")["stored"] is False
assert "SYNTHETIC SENSOR DEMO" in Path("sensors.txt").read_text()
assert read("assessment")["both_tests_completed"] == 0
assert read("assessment")["ble_statuses"] == {"canceled": 1}
assert read("summary")["analysis"]["snapshot_count"] == 1
assert read("summary")["journey"]["duration_minutes"] == 20
assert "session" not in read("summary")
with open("summary.csv") as stream:
    row = next(csv.DictReader(stream))
    assert row["ble_event_counts_min"] == "" and row["wifi_completed"] == "1"
assert "CLOSED" in Path("dashboard.txt").read_text()
assert read("history") == []
print("Installed CLI smoke test passed with synthetic data.")
PY
