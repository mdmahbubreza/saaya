# Phase 5 — optional user-owned context and report exports

## Context

A session may have a self-reported travel mode (walking, cycling, driving, public_transport, stationary, other, unknown), estimated integer duration 0–1440 minutes, and estimated integer distance 0–1,000,000 meters. Missing duration/distance are null, not zero. These fields do not identify a person or location. They are independent of aggregate observations, and do not change the data-quality interpretation. Set replaces the entire context; clear is explicit. Both open and closed sessions may be annotated. Session deletion and expiry removes context by foreign-key cascade. Existing databases are migrated additively.

## GPS diagnostic

GPS quality is a user-initiated, one-shot, own-device Termux:API request. It requires explicit --yes on every call and normal Android permission handling. The helper returns a location response to memory; Saaya checks the GPS provider and reported accuracy, emits only one of three coarse accuracy bands (up to 25 m, over 25 to 100 m, over 100 m), or an unavailable/error/timeout/insufficient-quality status. Fixed reason codes distinguish helper failures, Android API errors, missing provider and missing or invalid accuracy. Coordinates and raw response text are not displayed, logged or stored by Saaya. The result is not attached to sessions. No route, continuous sampling, background location or third-party positioning is implemented. Accuracy is an OS estimate; it does not prove a fix's accuracy, coverage or safety. Android/Termux may process location internally. The CLI times out the helper after 30 seconds; Android-side behavior is unverified.

Reference: https://github.com/termux/termux-api-package/blob/master/scripts/termux-location.in

## Reports

JSON and flat one-row CSV present aggregate summary statistics, test counts by status, notices, limitations and optional journey context. Missing statistics are JSON null or blank CSV cells. Session IDs and local bookkeeping timestamps are omitted unless explicitly included. No raw captures, GPS coordinates, paths to source reports, identifiers, or per-snapshot data are exported. Writes require a user-selected new destination; existing files are not replaced. File creation requests owner-only mode on supported filesystems. A write error can leave a partial new file; inspect files before sharing. Exported files are independent copies and not removed by SQLite deletion. Do not use shared/public storage unless you intend to share the exported data.

## Validation

Host tests check migration, context validation, clearing/deletion, export contents, overwrite protection, CLI workflow, GPS response minimization, failure handling and explicit consent. Physical Android testing remains pending.
