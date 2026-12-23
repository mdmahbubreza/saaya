# Architecture

## Constraints

Single stock Android phone; Termux CLI; no root, external radios, cloud or account required by the runtime. Android permission restrictions and radio hardware limitations apply. The tool cannot prove or disprove physical following. Aggregate feasibility counts do not link observations to individuals.

## Layers

- Python CLI: command parsing, prerequisites and user-visible limitations.
- Kotlin companion: minimal Android setup screen for declared feature and permission checks. Exports a capability-only JSON report with an explicit document picker. Optional explicitly initiated tests report aggregate cached Wi-Fi access-point and bounded foreground BLE event counts. No identifiers or location coordinates are retained.
- Planned local IPC: versioned, minimal messages; caller authentication and explicit authorization required before any data exchange. No public network endpoint.
- Local session storage: explicitly imported aggregate snapshots, bounded SQLite storage, manual expiry/deletion, no third-party device dossiers. See SESSIONS.md.
- User-owned optional journey context: self-reported mode/duration/distance, one-shot own-device GPS quality diagnostic with no persisted coordinates, and explicit summary export. See JOURNEY.md.
- Terminal UI: interactive local summary dashboard, data freshness, sensor limitations, explicit generic review reminders rather than unsupported person-location or danger claims. See DASHBOARD.md.

Kotlin source is implemented; APK build and handset verification are pending. Termux imports a manually exported, untrusted capability snapshot using a strict schema; it does not establish a live or authenticated IPC connection. Direct use of Kismet raw capture is not assumed on a stock Android phone.

## Integration boundaries

Standard Android Wi-Fi scans report visible access points, not arbitrary nearby phones. BLE visibility depends on advertising, permissions and OS behavior. Do not correlate changing identifiers, collect private communications, or attempt identity resolution. Direct users to Android's built-in unknown-tracker alerts when relevant.

References:
- https://developer.android.com/develop/connectivity/wifi/wifi-scan
- https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices
- https://support.google.com/android/answer/13658562
