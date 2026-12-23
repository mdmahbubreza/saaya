# Saaya Sensor Setup (0.2.0)

A minimal source-only Android companion for Phase 1b. It has no background service, no network permission, no scan implementation, and no dangerous permissions. The setup screen displays feature flags and permission status; a user explicitly exports the JSON to a local file through the Android document picker. The exported report contains only schema version, Android API level, a fixed mode, a false collection flag, four hardware booleans and four permission states.

## Build

Requires JDK 17, Android SDK platform 35, build tools 35.0.0 and Gradle 8.9. From this directory:

```sh
gradle :app:assembleDebug
```

Output: `app/build/outputs/apk/debug/app-debug.apk`.

The source does not include a Gradle Wrapper binary. If the private repository's manual Android build workflow is available, it can build a debug APK in GitHub Actions without a laptop. Run it only if you have available Actions minutes and are comfortable using them. No production signing credentials are required.

## Handset test

Install a built debug APK through Android's normal installer. Open Saaya Sensor Setup, confirm the screen states that it does not collect sensor data, then choose Export local JSON and save it in Downloads. Do not choose a cloud provider if you want the file to stay local. Run the command in the root README from Termux. The report is a capability snapshot, not proof of live sensor access, and not authenticated as originating from a handset.

No actual device capability or APK behavior has been validated in the current development environment. Hardware features may be declared even when disabled or inaccessible. Permission states are typically not_granted because the diagnostic APK intentionally does not declare dangerous permissions. Live authenticated IPC and actual sensor permissions are deferred to a later phase.
