# Phase 3 — local aggregate sessions

## Design

- A session ID is a random local database key, never a radio identifier.
- Explicit creation, import, close, history, report, delete, and expiry purge.
- Up to 100 sessions and 50 snapshots per session; users manage retention.
- A snapshot is a strict version-1 aggregate feasibility document. Its contents contain only permitted counts, test statuses, and schema metadata. Filenames, raw sensor records, location, network addresses, and personal identities are not stored.
- Imports are ordered by local sequence. Created/imported/closed timestamps are UTC bookkeeping, not measurement timestamps. Imported snapshots have no source authentication or trusted capture timestamp.
- Identical successive reports are noted as potentially repeated imports, not treated as separate evidence of an event. Counts are summarized via min/median/max across completed tests; failed tests never contribute zero. Wi-Fi and BLE are not combined into a score.
- Simulation is memory-only and identified as synthetic. Synthetic fixtures never enter the session database through the simulator.

## Storage

SQLite in Termux private application data by default, using foreign keys, transaction rollback, owner-only file creation (where supported) and secure_delete. Database contents are not independently encrypted. A user-selected path could expose data; use a private location. Purging requires explicit confirmation via --yes and removes only closed sessions at least 30 days old. Exported files remain separate and should be deleted by the user when no longer required. Storage deletion cannot promise irrecoverability on flash media.

## Validation

Host tests cover create, add, close/reopen, summary math, missing status, rejects, cascade deletion, expiry, limits, file mode, CLI workflow and synthetic separation. Native Android compile and handset coverage remain unverified. A low or high event count does not establish safety, intent or following.

Phase 5 adds optional self-reported mode, duration and distance in a separate session-linked table; no coordinates or routes are stored. Context is deleted with its session. Export files are separate and must be managed by the user.

Phase 6 uses read-only SQLite connections for history, reports and journey lookups. Write operations initialize schema changes. Use a regular file for the database. Symlink database paths are rejected.

[Walk mode](WALK.md) stores five validated counts only after confirmation in a new closed session. The optional walk_summaries table cascades on deletion and expiry. Read-only access to earlier databases needs no migration.
