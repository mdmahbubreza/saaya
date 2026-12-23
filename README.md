# Saaya

Experimental, offline-first personal safety awareness software for a single unrooted Android phone.

Saaya reviews local reports in Termux. The optional Android companion checks cached Wi-Fi results and counts BLE advertisement events in short foreground tests. Aggregate counts cannot determine whether a person is following you.

## Phase 6 handset review

CLI 0.7.0 adds an offline field review for one or more aggregate reports exported by the Android companion. Companion 0.3.1 includes permission handling fixes. Physical device validation is pending.

```sh
python -m saaya field-test ~/storage/downloads/saaya-feasibility.json
```

See the [field test guide](docs/FIELD_TEST.md) for the Android build, permission checks, optional battery comparison and installation smoke test.

## Quick start (Phase 1)

Install Termux and (optionally) the matching Termux:API add-on from the same supported distribution source. In Termux:

```sh
pkg install python git
# Optional, if the matching Termux:API add-on is installed
pkg install termux-api
```

Clone this private repository using your authorized GitHub credentials or transfer an authorized copy to your phone. Do not enter GitHub credentials into Saaya.

From the repository directory:

```sh
python -m saaya doctor
python -m saaya doctor --json
python -m saaya --help
```

Optional installation (Python 3.10+):

```sh
python -m pip install --no-build-isolation .
saaya doctor
```

The doctor checks command availability, Android API level when accessible, and whether the process appears to be running under Termux. A present command is not proof that an Android permission, usable sensor, or fresh observation is available.

## Development

```sh
python -m unittest discover -s tests -v
```

See [architecture](docs/ARCHITECTURE.md), [roadmap](docs/ROADMAP.md), and [Android test checklist](docs/ANDROID_TEST.md).

## Privacy and safety

No network access, account, root, external sensors or background scanning is required. An optional one-shot own-device GPS quality check accesses a location response only after explicit consent; coordinates are not displayed or retained by Saaya. Optional foreground tests count cached Wi-Fi results and BLE advertisement events without retaining identifiers. Future work must use bounded, user-initiated operations, communicate limitations and avoid persistent identifiers or identifying individuals. Android's built-in unwanted-tracker protections should remain enabled.

References: [Kismet](https://github.com/kismetwireless/kismet), [Chasing Your Tail NG](https://github.com/ArgeliusLabs/Chasing-Your-Tail-NG), [Termux:API](https://github.com/termux/termux-api). No upstream code is incorporated at this stage.

## Phase 1b: Android companion (source implemented; APK build pending)

The companion has only a small Android setup screen. Its capability report does not scan or collect locations or device identifiers. Optional explicit sensor tests may request Android runtime permissions. Export its JSON using the Android file picker and choose an on-device folder (e.g. Downloads). Termux reads the exported file only when you supply it explicitly:

```sh
termux-setup-storage
python -m saaya doctor --companion-report ~/storage/downloads/saaya-capabilities.json
```

Grant shared-storage access to Termux only if you choose this file-transfer method. The report is a manually imported, unverified snapshot, not a live bridge. See [Android build guide](android/README.md).

## Phase 2: bounded sensor feasibility checks (0.3.0)

The Android setup screen offers two user-initiated tests:

- Cached Wi-Fi: reports the count of access-point results and how many are at most 60 seconds old. No new Wi-Fi scan is triggered.
- BLE: counts advertisement callbacks for up to 10 seconds in the foreground. Leaving the screen cancels the test. The reported count is not a count of distinct devices.

The native code does not read addresses, device names, advertised contents, location coordinates or signal fingerprints. Neither test proves or disproves following.

Export the aggregate report to Downloads and run:

```sh
python -m saaya feasibility ~/storage/downloads/saaya-feasibility.json
```

The Python importer rejects unexpected fields, invalid status/count pairs, oversized files, duplicate fields and identifier-bearing additions. No report is automatically saved or uploaded. This remains source-only until the APK builds and controlled handset tests pass.

## Phase 3: local session summaries (CLI 0.4.0)

Try the synthetic scenarios without a phone or a database:

```sh
python -m saaya simulate --scenario mixed
python -m saaya simulate --scenario stale
```

To explicitly store your own aggregate feasibility reports:

```sh
python -m saaya session start
# Copy the session_id printed by the command
python -m saaya session add SESSION_ID ~/storage/downloads/saaya-feasibility.json
python -m saaya session finish SESSION_ID
python -m saaya history
python -m saaya report SESSION_ID
```

The CLI stores only schema-validated aggregate snapshots, their import order and local session management timestamps. Import time is not the radio observation time. Results may overlap or repeat; a report does not authenticate its source. The default SQLite file is `~/.local/share/saaya/sessions.sqlite3` (or under `XDG_DATA_HOME`). It is created with owner-only file permissions on supported filesystems; it is not encrypted independently from Android's storage protections. Do not use public/shared storage for the database.

Manage retention explicitly:

```sh
python -m saaya session delete SESSION_ID --yes
python -m saaya session purge-expired --yes
```

Purge removes closed sessions at least 30 days after closure. No automatic purge occurs; 100 sessions and 50 snapshots per session are enforced. Deletion removes records in SQLite; filesystem remnants, separate exports or backups are not guaranteed to be erased. Synthetic scenarios never write to session storage.

Reports provide counts, completion status and freshness limitations; no person identification, proximity inference, following determination or safety score. See [session design](docs/SESSIONS.md).

## Phase 4: interactive terminal dashboard (CLI 0.5.0)

```sh
python -m saaya dashboard
python -m saaya dashboard --once
python -m saaya dashboard --once --session SESSION_ID
python -m saaya dashboard --demo stale
```

The dashboard is a dependency-free, line-oriented terminal interface. It runs in Termux without requiring full-screen terminal libraries. Choose **S** (start), **O** (select), **I** (import a saved aggregate JSON), **F** (finish), **D** (delete with explicit confirmation), **R** (refresh), or **Q** (quit). Quitting leaves open sessions intact; the dashboard never initiates a sensor scan. The synthetic demo and a one-shot empty history view never create a database.

Data-quality notices distinguish missing results, empty/stale caches and possible duplicate imports. If notices exist, **N** offers an optional, confirmed Android notification containing only a generic review reminder via Termux:API, with no identifiers, counts or session details. It is not an emergency alert. A successful helper exit does not verify OS notification delivery.

Phase 4 used CLI 0.5.0 and Android companion 0.3.0. Android APK compilation and handset validation are still pending. See [dashboard guide](docs/DASHBOARD.md).

## Phase 5: journey context and report exports (CLI 0.6.0)

Optionally attach your own estimated travel mode, duration and distance to a session. These are self-reported, not GPS measurements, and are never aligned with radio observations.

```sh
python -m saaya journey set SESSION_ID --mode walking --duration-minutes 20 --distance-m 1200
python -m saaya journey show SESSION_ID
python -m saaya journey clear SESSION_ID --yes
```

The set command replaces the previous context (omitted values become unknown). The dashboard and report show it separately from observation analysis. No addresses, routes or third-party device positions are accepted.

Optional own-device GPS quality check (requires the Termux:API add-on and Android location permission):

```sh
python -m saaya journey gps-check --yes
```

The one-shot GPS request is subject to a 30-second helper timeout. Saaya returns only a coarse accuracy band or a failure status; no coordinates, raw output or GPS result is saved. The Android system or helper may handle location internally. This is not a location-sharing or route-tracking feature.

Export local summaries as new files:

```sh
python -m saaya export SESSION_ID summary.json --format json
python -m saaya export SESSION_ID summary.csv --format csv
```

Exports omit session IDs and timestamps by default. Explicitly add `--include-bookkeeping` if you need these local session metadata fields. The exported context and summaries can still reveal information about your own activity; keep exports private unless you choose to share them. Existing files are not overwritten, and exported files are not removed when deleting a session. For details see [journey and report design](docs/JOURNEY.md).
