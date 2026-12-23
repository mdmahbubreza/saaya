# Phase 1a handset test

> Historical Android prototype notes. For the current terminal-only workflow, see [Clone and run](../README.md#quick-start). No APK is required.

1. Use a stock Android handset, with Termux from a supported installation source.
2. Install Python and optionally Termux:API and its matching add-on as described in README.
3. Run `python -m saaya doctor` from the project directory.
4. Run `python -m saaya doctor --json`.
5. Check that your environment is detected and that missing commands are explicitly reported. A command present is not a verified sensor.
6. Share only the resulting prerequisite report if you want help troubleshooting. It does not read GPS, scan nearby devices or include the device's identifiers.

Record pass/fail and any setup error. The host-side tests use mocks and do not validate physical Android hardware, permissions or battery behavior.

## Phase 1b

Follow the [Android build and handset checklist](../android/README.md). Verify that exporting a capability report alone requests no dangerous permissions, reports declared features, exports only the allowed JSON fields and imports successfully. Test canceled export and malformed files.

## Phase 2

Run the controlled sensor test checklist in the [Android guide](../android/README.md). Verify permissions are only requested after a test is selected and canceling or pausing returns no BLE count. Import the aggregate report in Termux. Validate with consenting participants; counts are not evidence of following.

See the [Phase 6 handset checklist](FIELD_TEST.md) for controlled trials and battery comparisons.
