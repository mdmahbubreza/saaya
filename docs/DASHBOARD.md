# Local terminal dashboard

## Interaction

Run `python -m saaya` from the cloned repository in Termux. The explicit `dashboard` subcommand also works. The menu uses responsive one- or two-column layouts, with optional ANSI styling in compatible interactive terminals. It works without extra packages or fullscreen terminal requirements. Use `python -m saaya --plain` to disable colour and in-place progress updates. It displays a list of saved sessions, their lifecycle status, an explicitly selected session and aggregate count summaries. Use Enter after each action. Opening the menu never starts Wi-Fi checks. Choose **W** then **A** and confirm to use [automatic monitoring](WALK.md#automatic-monitoring).

| Key | Action |
|---|---|
| W | Enter [walk mode](WALK.md) and optionally save a new closed session |
| T | Show Android tracker guidance without accessing notifications |
| S | Create a new local session and select it |
| O | Select a saved session by displayed number |
| J | Enter or replace self-reported journey details after confirmation |
| E | Save a new JSON or CSV summary without bookkeeping fields |
| I | Import a user-selected aggregate JSON file into the open session |
| F | Finish the selected session |
| D | Delete selected session only after typing DELETE |
| R | Reload saved data |
| N | Ask to send a local generic data-quality reminder when notices exist |
| Q | Quit without changing active session state |

A closed session is not importable. EOF or Ctrl+C exits without silently closing the selected session. `--once` is a read-only display (creates no DB if missing). `--demo SCENARIO` displays synthetic data and never accesses the session database or notifications.

## Notifications

The implementation invokes the installed Termux:API notification helper with fixed review text, no shell command interpolation, no session IDs, no observation data, and a bounded timeout. It requests notification delivery only when the user affirmatively confirms in the dashboard; it never sends an emergency message or informs contacts. If the helper is missing or fails, terminal notices remain visible. The tool reports helper success separately from actual Android delivery, which requires a handset test.

Reference: https://github.com/termux/termux-api-package/blob/master/scripts/termux-notification.in

## Limitations

The dashboard shows self-reported journey details even when no aggregate reports are imported. It is not a live scan panel, radar, device tracker, threat score or guarantee of safety. Completed means test execution was reported, not that sensor coverage is adequate. Host tests simulate menu input and notification helper calls. Android hardware and delivery must be tested on a physical device.

Press **M** for a separate, explicitly confirmed [sensor context check](SENSORS.md). No result is attached to the selected session.
