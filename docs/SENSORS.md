# Foreground multi-sensor context (0.12.1)

Saaya's existing timed Wi-Fi repeat checks are unchanged. Sensor context is a separate,
explicitly initiated operation available from the terminal dashboard and walk menu
(key **M**). It never starts on app launch or automatically during the Wi-Fi timer.

## Quick start

Use a compatible Termux:API Android service and client package for the live Termux
checks. Install the client from your normal Termux package source if needed:

```sh
pkg install termux-api
python -m saaya doctor
python -m saaya sensors --demo
python -m saaya sensors --yes
```

Grant only permissions needed for the particular check in Android settings. Keep
the terminal active and operate it when stopped somewhere safe. Motion readings
use Termux:API's shared sensor service: stop any other Termux sensor session before
running this check. Expect up to roughly two minutes, mostly waiting for GPS.
Ctrl+C interrupts the client; Android service cleanup is best effort, and the
motion helper requests a bounded cleanup on failure or interruption.

Select only the sources you need; no unselected source is queried:

```sh
python -m saaya sensors --yes --only gps motion
python -m saaya sensors --yes --only cellular --json
python -m saaya sensors --yes --only wifi
python -m saaya sensors --yes --only ble --ble-report ~/storage/downloads/saaya-feasibility.json
```

JSON output is aggregate-only; it is not written to the session database. Redirect
it to a private file only if you explicitly want a copy. The demo is entirely
synthetic, requires no sensor permissions and does not save anything.

## Availability and interpretation

| Source | Mechanism | Result | Limits |
|---|---|---|---|
| Wi-Fi | Existing Termux cache reader | Count of usable recent access points | Cache may be stale, empty or incomplete; not a phone scanner |
| GPS | Two own-device one-shot GPS requests, separated by five seconds | Coarse accuracy band and displacement estimate | Requires fresh fixes (age <= 5 s), reported accuracy <= 100 m, plausible timing; displacement is not journey/route distance |
| Motion | Termux sensor list, then 12 linear-acceleration snapshots at approximately 500 ms | Device motion, low motion or inconclusive | Recognises underscore/hyphen vendor aliases; falls back to a calibrated accelerometer; timestamps not provided, and a cached sensor stream may contain repeated values |
| Cellular | Termux telephony cell information | Counts of registered/nonregistered records and counts by known radio technology | Records are not necessarily unique towers; freshness and coverage unknown; empty lists are not proof of absence |
| BLE | Existing optional Android companion, 10-second foreground advertisement count | Imported event count and test status | Standard Termux:API does not expose a BLE scan helper; the imported report is not live or authenticated, and cannot count unique devices |

GPS displacement is reported only if the estimated distance exceeds twice the sum
of reported accuracy estimates plus 5 metres. Otherwise the result is
`no_resolved_displacement`, which is **not** proof of no movement. A second-fix
failure leaves the first fix's coarse quality as partial data. No speed,
coordinates, timestamps or route are returned or retained.

Linear acceleration motion requires a complete 12-frame helper response with at least eight usable
frames and at least three distinct vectors. Three or more acceleration magnitudes
at or above 0.5 m/s² give a device-motion observation; all magnitudes up to
0.2 m/s² give low-motion context; in between is inconclusive. These thresholds
are experimental and not calibrated for individual handsets. Motion may reflect
handling, vibration or travel; steady travel can produce low acceleration.

If there is no recognised linear acceleration sensor, the calibrated accelerometer fallback uses variation around the median acceleration magnitude. It never infers stationary or low motion from gravity-inclusive samples. GPS rejection results include fixed reason codes for API errors, provider, accuracy, fix age and timing.

Cellular data may contain location-related identifiers internally. Saaya uses
only allowlisted radio types and registration flags to count records. It never
queries phone/SIM identities, stores tower IDs, maps towers or infers anyone's
location. Nonregistered records are labelled neighbour records for convenience;
they are not a verified list of nearby physical towers.

## BLE companion

The optional Kotlin companion is separate from the terminal package. To get a
real BLE aggregate count, build/install the companion using the
[Android guide](../android/README.md), open it and tap **Test BLE (10 seconds)**.
After granting permissions, tap again if requested. Keep the app visible until
the test completes, then tap **Export aggregate test results** and save locally
(e.g. Downloads). Provide that file explicitly to the CLI. A report contains
only aggregate results, and its date and origin are not verified by Saaya.

If Termux cannot access Downloads, grant storage access through its normal
`termux-setup-storage` flow or copy the exported file to a location Termux can
read. No storage permission is necessary if you skip BLE import. This optional
companion requires a separate APK build; it is not included in the Python
zipapp and is not required for other sensors.

## Combined context, false positives and privacy

The context view distinguishes successful current helper checks (which may read
cached data), partial data, imported BLE, and missing/unselected sensors. It
combines only own-device motion cues, e.g. GPS displacement with low acceleration
can be consistent with steady travel. Weak GPS plus low acceleration does not
establish stationary status. Sequential checks are not synchronized.

Radio counts provide environmental context; they are not combined into a
personal safety or suspicion score. No cross-radio identifier correlation,
third-party location inference or device identity resolution is attempted. A
shared hotspot, transport network, repeated cache and sensor noise can all
produce misleading patterns. Missing data is null/unknown, not a zero reading.

Coordinates, raw sensor vectors, cell identifiers and Wi-Fi addresses may be
processed temporarily in memory by the helpers and CLI. They are not logged,
displayed or stored by Saaya. This feature makes no network calls and starts no
background service of its own; Termux:API may run bounded Android-side services.
The existing session database schema and walk summaries are unchanged.
A sensor context check inside a walk does not count as a Wi-Fi repeat sample
or get saved with the walk.

## Validation

Host tests cover helper output parsing, rejected stale data, incomplete/malformed
samples, missing data, cleanup attempts, consent, privacy minimization, BLE
report import, mobile-width terminal rendering and package startup. Physical
Android permissions, timing, hardware availability, battery and thresholds
remain unverified; test on your own handset before relying on any observation.

References (implementation details vary by installed Termux distribution):
- [Termux API client command list](https://github.com/termux/termux-api-package/blob/master/CMakeLists.txt)
- [Termux location API](https://github.com/termux/termux-api/blob/master/app/src/main/java/com/termux/api/apis/LocationAPI.java)
- [Termux sensor API](https://github.com/termux/termux-api/blob/master/app/src/main/java/com/termux/api/apis/SensorAPI.java)
- [Termux telephony API](https://github.com/termux/termux-api/blob/master/app/src/main/java/com/termux/api/apis/TelephonyAPI.java)
