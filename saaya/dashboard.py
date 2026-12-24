"""Dependency-free, narrow-screen terminal dashboard; no background monitoring."""

import sqlite3
from pathlib import Path

from . import __version__, sensors
from .companion import ReportError
from .journey import JourneyError, MODES, MAX_DURATION_MIN, MAX_DISTANCE_M
from .export import write_export
from .feasibility import load_feasibility
from .notifications import notify_review
from .sessions import SessionError
from .simulation import simulate
from .walk import run_walk, render_summary, TRACKERS
from .terminal import Theme, Console, result_role

LIMITATION = "No background scanning. Walk mode is user-led. No result establishes safety or following."


def _status_line(name, sensor):
    statuses = sensor["statuses"]
    completed = statuses.get("completed", 0)
    total = sum(statuses.values())
    if total == 0:
        return f"{name}: NO SNAPSHOTS"
    if completed == 0:
        return f"{name}: NO COMPLETED TESTS ({total} recorded)"
    return f"{name}: {completed}/{total} completed"


def _metric(label, values):
    if values is None:
        return f"{label}: not available"
    return f"{label}: {values['min']} / {values['median']:g} / {values['max']}"


def render_analysis(analysis, theme=None):
    t = theme or Theme()
    lines = [
        t.section("Imported reports"),
        t.wrap(f"Imported snapshots: {analysis['snapshot_count']}", "strong"),
        t.wrap(_status_line("Wi-Fi", analysis["wifi"]), "strong"),
        t.wrap(_metric("  Cached min/median/max", analysis["wifi"]["cached_counts"])),
        t.wrap(_metric("  Fresh min/median/max", analysis["wifi"]["fresh_counts"])),
        t.wrap(_status_line("BLE", analysis["ble"]), "strong"),
        t.wrap(_metric("  Events min/median/max", analysis["ble"]["event_counts"])),
        "",
        t.section("Data quality"),
    ]
    if analysis["notices"]:
        lines.extend(t.wrap("- " + note, "warn") for note in analysis["notices"])
    else:
        lines.append(t.wrap("No specific data-quality notices in this summary."))
    lines.extend(["", t.wrap(analysis["limitation"], "muted")])
    return "\n".join(lines)


def render_dashboard(history, report=None, theme=None):
    t = theme or Theme()
    lines = [t.title("Local session dashboard", logo=True),
             t.wrap("Offline | Local storage | User-controlled", "muted"),
             t.wrap(LIMITATION, "warn"), "",
             t.section(f"Saved sessions: {len(history)}")]
    for index, row in enumerate(history, 1):
        state = "CLOSED" if row["closed_at"] is not None else "OPEN"
        label = f" {index:>3}. {row['id'][:8]}  {state}  {row['snapshot_count']} snapshots"
        lines.append(t.wrap(label, "muted" if state == "CLOSED" else "strong"))
    if report is None:
        lines += ["", t.wrap("No session selected. Select or start a session.", "muted")]
    else:
        session = report["session"]
        state = "CLOSED" if session["closed_at"] is not None else "OPEN"
        lines += ["", t.section(f"Selected session | {state}"), t.wrap(session["id"], "muted")]
        journey = report.get("journey")
        if journey:
            lines.append(t.wrap("Self-reported journey: " + journey["mode"], "strong"))
            if journey["duration_minutes"] is not None:
                lines.append(t.wrap(f"Duration: {journey['duration_minutes']} min"))
            if journey["distance_m"] is not None:
                lines.append(t.wrap(f"Distance: {journey['distance_m']} m"))
        if "walk" in report:
            lines.extend([t.section("Walk | Saved counts"), render_summary(report["walk"], theme=t)])
        if report["analysis"]["snapshot_count"]:
            lines.append(render_analysis(report["analysis"], theme=t))
        elif "walk" not in report:
            lines.append(t.wrap("No reports imported. Use J for travel details.", "muted"))
    return "\n".join(lines)


def render_demo(scenario, theme=None):
    t = theme or Theme()
    scenario_data = simulate(scenario)
    return "\n".join([t.title("SYNTHETIC DEMO", logo=True),
                      t.wrap(f"Scenario: {scenario}", "strong"),
                      t.wrap("No data saved; no sensors accessed.", "muted"), "",
                      render_analysis(scenario_data["analysis"], theme=t)])


DASHBOARD_MENU = (
    ("W", "Walk"), ("T", "Tracker help"),
    ("M", "Sensor context"),
    ("S", "Start session"), ("O", "Select session"),
    ("J", "Journey"), ("E", "Export report"),
    ("I", "Import report"), ("F", "Finish session"),
    ("R", "Refresh"), ("N", "Local reminder"),
    ("D", "Delete session"), ("Q", "Quit"),
)


def _optional_number(read, label, limit):
    answer = read(f"{label} (0-{limit}, blank if unknown): ").strip()
    if not answer:
        return None
    if (not answer.isascii() or not answer.isdecimal() or
            len(answer) > len(str(limit)) or int(answer) > limit):
        raise JourneyError(f"Enter a whole number from 0 to {limit}")
    return int(answer)


def _edit_journey(store, selected, report, read, write):
    write("Travel mode")
    for index, mode in enumerate(MODES, 1):
        write(f"  {index}. {mode.replace('_', ' ')}")
    answer = read("Mode number (blank to cancel): ").strip()
    if not answer:
        return
    if answer not in {str(i) for i in range(1, len(MODES) + 1)}:
        write("Invalid mode. Journey unchanged.")
        return
    mode = MODES[int(answer) - 1]
    minutes = _optional_number(read, "Minutes", MAX_DURATION_MIN)
    meters = _optional_number(read, "Meters", MAX_DISTANCE_M)
    verb = "Replace existing journey" if report["journey"] else "Save journey"
    if read(f"{verb}? [y/N]: ").strip().lower() == "y":
        store.set_journey(selected, mode, minutes, meters)
        write("Journey saved.")
    else:
        write("Journey unchanged.")


def _export_summary(report, read, write):
    name = read("New .json or .csv file (blank to cancel): ").strip()
    if not name:
        return
    suffix = Path(name).suffix.lower()
    if suffix not in {".json", ".csv"}:
        write("Choose a .json or .csv file.")
        return
    try:
        write_export(name, report, suffix[1:])
    except FileExistsError:
        write("File already exists. Choose a new name.")
    except (ValueError, RuntimeError):
        write("Invalid export path.")
    else:
        write("Summary exported without session ID or timestamps.")


def run_dashboard(store, *, selected=None, once=False, read=None, write=None, notify=None, console=None):
    """Menu driven by explicit user input. EOF/interrupt exits without changing session state."""
    ui = console or Console(read=read, write=write)
    read = ui.ask

    def write(message):
        ui.say(message, result_role(message))
    notify = notify_review if notify is None else notify
    while True:
        try:
            history = store.history()
            if selected is not None and not any(row["id"] == selected for row in history):
                write("Selected session no longer exists.")
                if once:
                    return 2
                selected = None
            report = store.report(selected) if selected is not None else None
            ui.emit(render_dashboard(history, report, theme=ui.theme))
            if once:
                return 0
            ui.emit("\n" + ui.theme.section("Actions") + "\n" + ui.theme.menu(DASHBOARD_MENU))
            action = read("Action: ").strip().lower()
            if action == "q":
                return 0
            if action == "r":
                continue
            if action == "w":
                selected = run_walk(store, console=ui) or selected
            elif action == "m":
                sensors.interactive(ui)
            elif action == "t":
                write(TRACKERS)
            elif action == "s":
                selected = store.start()
                write("Session started.")
            elif action == "o":
                if not history:
                    write("No saved sessions.")
                    continue
                choice = read("Session number: ").strip()
                if not choice.isascii() or not choice.isdecimal() or len(choice) > 3 or not 1 <= int(choice) <= len(history):
                    write("Invalid session number.")
                    continue
                selected = history[int(choice) - 1]["id"]
            elif action in {"i", "f", "d", "n", "j", "e"}:
                if selected is None:
                    write("Select a session first.")
                    continue
                if action == "j":
                    _edit_journey(store, selected, report, read, write)
                elif action == "e":
                    _export_summary(report, read, write)
                elif action == "i":
                    if report["session"]["closed_at"] is not None:
                        write("Session is closed.")
                        continue
                    path = read("Aggregate JSON file (empty to cancel): ").strip()
                    if path:
                        number = store.add(selected, load_feasibility(str(Path(path).expanduser())))
                        write(f"Imported snapshot {number}.")
                elif action == "f":
                    store.finish(selected)
                    write("Session closed.")
                elif action == "d":
                    if read("Type DELETE to remove this local session: ").strip() == "DELETE":
                        store.delete(selected)
                        selected = None
                        write("Session deleted.")
                    else:
                        write("Deletion canceled.")
                elif action == "n":
                    if not report["analysis"]["notices"]:
                        write("No data-quality notice to remind you about.")
                    elif read("Send a generic local Android review reminder? [y/N]: ").strip().lower() == "y":
                        write(notify())
                    else:
                        write("Reminder canceled.")
            else:
                write("Unknown action.")
        except (EOFError, KeyboardInterrupt):
            write("\nDashboard closed. Saved sessions are unchanged by exit.")
            return 0
        except (SessionError, JourneyError, ReportError, OSError, sqlite3.Error) as exc:
            write(f"Operation failed: {exc}")
            if once:
                return 2
            # A persistent DB error must not loop automatically.
            try:
                if read("Press Enter to retry, or Q to quit: ").strip().lower() == "q":
                    return 2
            except (EOFError, KeyboardInterrupt):
                return 2
