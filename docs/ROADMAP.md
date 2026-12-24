# Roadmap

The active target is the Termux terminal. The optional Android companion provides an aggregate BLE report when explicitly used.

| Phase | Scope | Status |
|---|---|---|
| 0 | Repository, architecture, privacy and feasibility boundaries | Implemented |
| 1a | Dependency-free Python CLI and prerequisite checks | Implemented; Android verification pending |
| 1b | Android-native Kotlin capability and permission report export/import (live IPC deferred) | Historical prototype |
| 2 | Controlled, user-initiated aggregate sensor feasibility tests | Historical prototype |
| 3 | Privacy-preserving local session summaries and synthetic tests | Implemented; host tests passed |
| 4 | Terminal safety UX and notifications | Implemented; host tests passed, Android delivery pending |
| 5 | User-owned journey context and reports | Implemented; host tests passed, GPS handset check pending |
| 6 | [Field testing and hardening](FIELD_TEST.md) | CLI checks and installation tests passed. Battery and handset trials pending |
| 7 | [Direct terminal launch, journey entry, exports and optional packaging](TERMINAL.md) | CLI 0.8.0 host tests passed. Physical Termux check pending |
| 8 | [Foreground check-ins and Wi-Fi cache comparisons](WALK.md) | CLI 0.9.0 implemented. Thresholds experimental |
| 9 | Readiness diagnostic, private walk history and exports | Host workflow verified. Handset tests pending |
| 10 | [Opt-in timed Wi-Fi checks](WALK.md#automatic-monitoring) | CLI 0.10.0 host tests passed. Physical Termux check pending |
| 11 | [Responsive terminal styling, live countdown and plain mode](TERMINAL.md#terminal-appearance) | CLI 0.11.0 host tests passed. Physical Termux check pending |

| 12 | [Foreground sensor context checks](SENSORS.md) | CLI 0.12.0 implemented; BLE report import only, physical handset tests pending |

| 12a | Handset sensor-name compatibility and GPS rejection diagnostics | CLI 0.12.1; handset retest pending |

Gate: do not describe the project as validated following detection until appropriate testing supports its claims; radio recurrence alone is not proof of intent or identity.
