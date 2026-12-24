# Saaya Sensor Setup (0.3.1)

> Optional companion for the controlled BLE test in [sensor context](../docs/SENSORS.md). No APK is required for the other terminal checks. The companion has no live terminal IPC.

A minimal source-only Android companion for Phases 1b and 2. It has no background service or Internet permission. Optional runtime permissions are requested only when the user chooses a sensor test. The setup screen displays feature flags and permission status; a user explicitly exports the JSON to a local file through the Android document picker. The exported report contains only schema version, Android API level, a fixed mode, a false collection flag, four hardware booleans and four permission states.

## Build

Requires JDK 17, Android SDK platform 35, build tools 35.0.0 and Gradle 8.9. From this directory:

```sh
gradle :app:assembleDebug
```

Output: `app/build/outputs/apk/debug/app-debug.apk`.

The source does not include a Gradle Wrapper binary. If the private repository's manual Android build workflow is available, it can build a debug APK in GitHub Actions without a laptop. Run it only if you have available Actions minutes and are comfortable using them. No production signing credentials are required.

## Handset test

Install a built debug APK through Android's normal installer. Open Saaya Sensor Setup, confirm the screen describes aggregate-only optional tests, then choose Export local JSON and save it in Downloads. Do not choose a cloud provider if you want the file to stay local. Run the command in the root README from Termux. The report is a capability snapshot, not proof of live sensor access, and not authenticated as originating from a handset.

No actual device capability or APK behavior has been validated in the current development environment. Hardware features may be declared even when disabled or inaccessible. Permission states depend on explicit user approval. Wi-Fi tests may require precise-location permission even though no coordinates are read. BLE tests request Nearby Devices on Android 12+ or location permission on earlier versions. Live authenticated IPC and actual sensor permissions are deferred to a later phase.

## Controlled sensor test

Keep the screen visible, enable Wi-Fi/Bluetooth using Android's own settings, and select a test. If a permission prompt appears, grant it only if comfortable and tap the test again. No radios are enabled programmatically. Modern BLE scanning declares neverForLocation; this can filter some advertisements. Wi-Fi reads cached results; an empty or stale cache does not indicate radio absence. BLE runs at most 10 seconds, can be canceled, and is canceled whenever the activity pauses. No result is exported while a BLE test is running.

Save the aggregate JSON using the local document picker, then import it with `python -m saaya feasibility FILE` or `python -m saaya sensors --yes --only ble --ble-report FILE`. The importer does not authenticate the file or determine device identity or intent. Empty results do not establish safety.

Test denied permissions, disabled radios, screen dismissal/cancel, empty or stale Wi-Fi cache, ten-second BLE completion and export/import. Conduct tests with consenting participants in controlled settings. Do not use the test to confront anyone.

The companion clears the previous count when a permission request starts. Test grant and denial separately using the [Phase 6 checklist](../docs/FIELD_TEST.md).
