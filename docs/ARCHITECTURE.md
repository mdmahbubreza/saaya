# Architecture

## Constraints

Single stock Android phone; Termux CLI; no root, external radios, cloud or account required by the runtime. Android permission restrictions and radio hardware limitations apply. The tool cannot prove or disprove physical following. Aggregate feasibility counts do not link observations to individuals.

## Layers

- Python CLI: command parsing, prerequisites and user-visible limitations.
- Terminal entry point and optional standalone installer. The Python standard library provides the runtime. See [terminal guide](TERMINAL.md).
- [Walk mode](WALK.md) handles explicit manual check-ins and optional Termux:API Wi-Fi cache reads. Session-local keyed values exist only in memory. Saving writes five aggregate counters.
- Strict import of existing aggregate JSON files on request. Importing a document does not verify its origin.
- Local session storage: explicitly imported aggregate snapshots, bounded SQLite storage, manual expiry/deletion, no third-party device dossiers. See SESSIONS.md.
- User-owned optional journey context: self-reported mode/duration/distance, one-shot own-device GPS quality diagnostic with no persisted coordinates, and explicit summary export. See JOURNEY.md.
- [Sensor context](SENSORS.md): bounded, opt-in GPS, linear acceleration, cellular and Wi-Fi context reads; optional aggregate BLE import. Sequential observations remain in memory; only own-device motion cues are combined.
- Terminal UI: interactive local summary dashboard, data freshness, sensor limitations, explicit generic review reminders rather than unsupported person-location or danger claims. See DASHBOARD.md.

The Kotlin companion is optional for a controlled BLE advertisement test and JSON export. The terminal build excludes it. Other sensor checks require no custom Android build. Optional Termux:API commands communicate with their own Android service.

## Integration boundaries

Standard Android Wi-Fi scans report visible access points, not arbitrary nearby phones. BLE visibility depends on advertising, permissions and OS behavior. Do not correlate changing identifiers, collect private communications, or attempt identity resolution. Direct users to Android's built-in unknown-tracker alerts when relevant.

References:
- https://developer.android.com/develop/connectivity/wifi/wifi-scan
- https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices
- https://support.google.com/android/answer/13658562
