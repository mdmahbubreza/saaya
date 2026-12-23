# Phase 6 handset validation

> Historical Android prototype notes. For the current terminal-only workflow, see [Clone and run](../README.md#quick-start). No APK is required.

The CLI accepts saved aggregate reports only. It never starts a radio, sends a notification, reads GPS, or writes a session during a field review. A passing CLI run means the documents were processed successfully. Inspect the reported outcomes separately.

## Run on one phone

1. Build the companion using the [manual debug build](https://github.com/mdmahbubreza/saaya/actions/workflows/android-build.yml) on main. Download the APK artifact after a successful run and install it on the test handset. Keep the private repository and exported files local to your account.
2. In Termux, update your checkout with `git pull --ff-only`. Use `python -m saaya --version` from the project directory to confirm CLI 0.7.0. The companion version for the permission fixes is 0.3.1.
3. Open Saaya Sensor Setup. Check that no tests run until selected. Export the capability JSON locally. Run both optional tests while the screen stays visible. A permission grant requires a second tap. Save each aggregate report under a new name in Downloads. Run each test afresh for each trial because a file can include an earlier result from the other sensor.
4. With Termux access to the chosen files, substitute your actual filenames in the commands below. If necessary, use the storage setup described in the README. Start with a single file.

```sh
python -m saaya field-test ~/storage/downloads/saaya-feasibility.json
python -m saaya field-test ~/storage/downloads/trial-*.json \
  --capabilities ~/storage/downloads/saaya-capabilities.json
```

The CLI validates 1–50 aggregate documents. Invalid input exits with code 2. Missing, canceled, failed and completed trials have separate status counts. Review identical contents before counting trials as independent. Report files lack a verified observation time or source identity. A capability file provides separate context and may come from a different device.

## Handset checks

| Exercise | Expected outcome |
| --- | --- |
| Open the app and export setup | No test or permission prompt on launch |
| Deny permission after an earlier test | Affected test shows permission_denied with null counts, and no prior success remains |
| Grant permission | Affected test shows not_run until tapped again |
| Disable a radio | With permission granted, the corresponding test should report unavailable or a clear error |
| Cancel BLE, background the activity, then reopen | No completed count for the interrupted test. Activity recreation may reset to not_run |
| Run a foreground BLE test to completion | Only the aggregate count and nominal 10-second window are present |
| Read cached Wi-Fi results | Fresh count cannot exceed total. Empty or stale results require review |
| Review in Termux | No file paths, radio identifiers or coordinates in field-test output |
| Test notification fallback | Use dashboard N with a data-quality notice. Decline first, then approve if desired. Record actual Android delivery separately from helper success |

Record actual outcomes, number of completed trials, canceled tests, denied permissions, and any surprising notices. Count repeated or unhelpful reminders manually per confirmed request. Saaya has no following classifier. These trials cannot measure stalking detection accuracy or false-positive rates.

## Optional whole-phone battery comparison

Use equal, unplugged windows with the same brightness, screen-on time, location, radio settings and other apps. For example, use 30 minutes with the setup screen idle and another 30 minutes with one manual Wi-Fi and BLE test every five minutes. Record the battery percentage at each start and end. Repeat in reverse order to check variability. Stop if the phone gets unusually hot. The following numbers are synthetic.

```sh
python -m saaya field-test ~/storage/downloads/trial-*.json --battery 30 90 88 87 84
```

The five arguments are minutes per window, baseline start/end percentages and test start/end percentages. This example gives drops of 2 and 3 percentage points, a difference of +1. The difference may be negative. Charging or unequal windows invalidate the comparison. The CLI rejects rising readings but cannot check the rest of the conditions. Rounding and other activity can dominate this estimate.

## Host verification

From the source checkout, run the following with Python 3.10+, pip, venv, setuptools and wheel installed.

```sh
python3 -m unittest discover -s tests -q
sh scripts/check-install.sh
```

The script builds a wheel with local build tools, installs it into a disposable environment and exercises the installed CLI in temporary storage with synthetic data. No network dependency is needed. Android compilation, physical radio results, battery use, GPS and notification delivery are separate checks.
