# Roadmap

| Phase | Scope | Status |
|---|---|---|
| 0 | Repository, architecture, privacy and feasibility boundaries | Implemented |
| 1a | Dependency-free Python CLI and prerequisite checks | Implemented; Android verification pending |
| 1b | Android-native Kotlin capability and permission report export/import (live IPC deferred) | Source implemented; APK and handset validation pending |
| 2 | Controlled, user-initiated aggregate sensor feasibility tests | Source implemented; APK and handset validation pending |
| 3 | Privacy-preserving local session summaries and synthetic tests | Implemented; host tests passed |
| 4 | Terminal safety UX and notifications | Implemented; host tests passed, Android delivery pending |
| 5 | User-owned journey context and reports | Implemented; host tests passed, GPS handset check pending |
| 6 | [Field testing and hardening](FIELD_TEST.md) | CLI checks and installation tests passed. Android build, battery and handset trials pending |
| 7 | Packaging and release after review | Planned |

Gate: do not describe the project as validated following detection until appropriate testing supports its claims; radio recurrence alone is not proof of intent or identity.
