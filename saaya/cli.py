"""Saaya offline command line interface."""

import argparse
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence

from . import __version__
from .doctor import diagnose
from .wifi import readiness
from .installer import destination, package_program, uninstall
from .companion import load_report, ReportError
from .feasibility import load_feasibility
from .sessions import SessionStore, SessionError, default_db
from .simulation import SCENARIOS, simulate
from .dashboard import render_demo, run_dashboard
from .journey import MODES, JourneyError, gps_quality
from .export import write_export
from .field import evaluate
from .walk import run_walk, demo, TRACKERS, HELP
from .terminal import Console, Theme
from . import sensors


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="saaya", description="Offline Termux session and report tools. Run saaya to open the dashboard.")
    parser.add_argument("--plain", action="store_true", help="Disable ANSI colours and live countdowns")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--db", metavar="FILE", help="Session database override (default: private local data directory)")
    commands = parser.add_subparsers(dest="command", required=True)
    walk = commands.add_parser("walk", help="Start a foreground walk with manual check-ins and optional Wi-Fi stops")
    walk_mode = walk.add_mutually_exclusive_group()
    walk_mode.add_argument("--auto", action="store_true", help="Offer timed Wi-Fi checks with a stop control")
    walk_mode.add_argument("--demo", action="store_true", help="Preview a synthetic repeat without sensor access")
    sensor = commands.add_parser("sensors", help="Run opt-in foreground sensor context checks")
    sensor.add_argument("--yes", action="store_true", help="Consent to selected local sensor reads")
    sensor.add_argument("--only", nargs="+", choices=sensors.SENSORS, help="Limit checks to selected sources")
    sensor.add_argument("--ble-report", metavar="FILE", help="Optional exported aggregate Android BLE report")
    sensor.add_argument("--demo", action="store_true", help="Use synthetic data only")
    sensor.add_argument("--json", action="store_true", help="Print aggregate JSON instead of the terminal view")
    commands.add_parser("tracker-help", help="Explain Android unknown tracker alerts")
    commands.add_parser("install", help="Install or update the standalone terminal command")
    remove = commands.add_parser("uninstall", help="Remove the managed command and keep local data")
    remove.add_argument("--yes", action="store_true", help="Confirm command removal")
    doctor = commands.add_parser("doctor", help="Check prerequisites. No sensor access by default")
    doctor.add_argument("--json", action="store_true", help="Print machine-readable diagnostics")
    doctor.add_argument("--check-wifi", action="store_true", help="Try one Termux:API cache read with --yes")
    doctor.add_argument("--yes", action="store_true", help="Consent to briefly process Wi-Fi addresses in memory")
    doctor.add_argument("--companion-report", metavar="FILE", help="Read a user-exported capability report")
    test = commands.add_parser("feasibility", help="Read an aggregate-only sensor test report")
    test.add_argument("file", help="Saved aggregate JSON file")
    test.add_argument("--json", action="store_true", help="Print validated report")
    session = commands.add_parser("session", help="Manage explicitly saved aggregate sessions")
    ops = session.add_subparsers(dest="operation", required=True)
    ops.add_parser("start")
    add = ops.add_parser("add")
    add.add_argument("id")
    add.add_argument("file")
    finish = ops.add_parser("finish")
    finish.add_argument("id")
    delete = ops.add_parser("delete")
    delete.add_argument("id")
    delete.add_argument("--yes", action="store_true", help="Confirm local session deletion")
    purge = ops.add_parser("purge-expired")
    purge.add_argument("--yes", action="store_true", help="Delete closed sessions at least 30 days old")
    commands.add_parser("history", help="List saved sessions")
    report_parser = commands.add_parser("report", help="Summarize one saved session")
    report_parser.add_argument("id")
    sim = commands.add_parser("simulate", help="Run a synthetic scenario without saving data")
    sim.add_argument("--scenario", choices=SCENARIOS, default="mixed")
    dashboard = commands.add_parser("dashboard", help="Open the interactive local session dashboard")
    mode = dashboard.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Print a read-only view and exit")
    mode.add_argument("--demo", choices=SCENARIOS, help="Show a synthetic preview without using storage")
    dashboard.add_argument("--session", metavar="ID", help="Select an existing session")
    journey = commands.add_parser("journey", help="Optional self-reported journey context")
    journey_ops = journey.add_subparsers(dest="journey_action", required=True)
    set_context = journey_ops.add_parser("set")
    set_context.add_argument("id")
    set_context.add_argument("--mode", choices=MODES, required=True)
    set_context.add_argument("--duration-minutes", type=int)
    set_context.add_argument("--distance-m", type=int)
    show_context = journey_ops.add_parser("show")
    show_context.add_argument("id")
    clear_context = journey_ops.add_parser("clear")
    clear_context.add_argument("id")
    clear_context.add_argument("--yes", action="store_true")
    gps = journey_ops.add_parser("gps-check", help="Check own-device GPS accuracy estimate (no coordinates shown or saved)")
    gps.add_argument("--yes", action="store_true", help="Explicitly consent to one own-device GPS query")
    export = commands.add_parser("export", help="Write a local session summary without overwriting files")
    export.add_argument("id")
    export.add_argument("file")
    export.add_argument("--format", choices=("json", "csv"), required=True)
    export.add_argument("--include-bookkeeping", action="store_true", help="Include session ID and local management timestamps")
    field = commands.add_parser("field-test", help="Review aggregate handset trials without saving them")
    field.add_argument("reports", nargs="+", metavar="FILE")
    field.add_argument("--capabilities", metavar="FILE", help="Optional Android capability report")
    field.add_argument("--battery", nargs=5, type=int,
                       metavar=("MIN", "BASE_START", "BASE_END", "TEST_START", "TEST_END"),
                       help="Equal-length unplugged trials, whole percentages")
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv == ["--plain"]:
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            parser.print_help()
            return 0
        argv += ["dashboard"]
    args = parser.parse_args(argv)
    ui = Console(theme=Theme.detect(plain=args.plain))
    if args.command == "sensors":
        if args.demo:
            if args.yes or args.only or args.ble_report:
                parser.error("--demo cannot be combined with live check options")
            result = sensors.demo()
        else:
            if not args.yes:
                parser.error("Sensor reads require --yes. " + sensors.CONSENT)
            if args.ble_report and args.only and "ble" not in args.only:
                parser.error("--ble-report requires BLE to be selected")
            selected = args.only or sensors.SENSORS
            if "motion" in selected:
                print("Stop other Termux sensor sessions before this shared-service check.", file=sys.stderr)
            try:
                result = sensors.collect(selected=selected, ble_report=args.ble_report,
                                         progress=None if args.json else
                                         lambda name: ui.say("Checking " + name.upper() + "..."))
            except KeyboardInterrupt:
                print("Sensor check canceled. Nothing saved.", file=sys.stderr)
                return 130
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            ui.emit(sensors.render(result, ui.theme))
        return 0
    if args.command == "tracker-help":
        ui.say(HELP, "warn")
        ui.say(TRACKERS)
        return 0
    if args.command == "walk":
        if args.demo:
            ui.emit(demo(ui.theme))
            return 0
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            parser.error("Walk mode needs an interactive terminal. Try walk --demo.")
        try:
            run_walk(SessionStore(args.db or default_db()), auto=args.auto, console=ui)
        except (SessionError, ReportError, OSError, sqlite3.Error) as exc:
            parser.error(str(exc))
        return 0
    if args.command in {"install", "uninstall"}:
        try:
            if args.command == "install":
                target = destination()
                package_program(target)
                print(f"Installed Saaya {__version__} at {target}")
                if str(target.parent) not in os.get_exec_path():
                    print('Add the command to this shell with export PATH="$HOME/.local/bin:$PATH"'
                          if target.parent == Path.home() / ".local" / "bin"
                          else 'Add the command to this shell with export PATH="$PREFIX/bin:$PATH"')
            else:
                if not args.yes:
                    parser.error("Removing the installed command requires --yes")
                print(f"Removed {uninstall()}. Sessions and exported files were kept.")
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            parser.error(str(exc))
        return 0
    if args.command == "field-test":
        try:
            result = evaluate(args.reports, args.capabilities, args.battery)
        except ReportError as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2))
        return 0
    if args.command == "journey" and args.journey_action == "gps-check":
        if not args.yes:
            parser.error("Own-device GPS query requires --yes; no coordinates are retained.")
        print(json.dumps(gps_quality(), indent=2))
        return 0
    if args.command in {"journey", "export"}:
        store = SessionStore(args.db or default_db())
        try:
            if args.command == "export":
                path = write_export(args.file, store.report(args.id), args.format,
                                    include_bookkeeping=args.include_bookkeeping)
                result = {"exported": str(path), "format": args.format,
                          "bookkeeping_included": args.include_bookkeeping}
            elif args.journey_action == "set":
                result = store.set_journey(args.id, args.mode, args.duration_minutes, args.distance_m)
            elif args.journey_action == "show":
                result = store.journey(args.id)
            else:
                if not args.yes:
                    parser.error("Clearing journey context requires --yes")
                store.clear_journey(args.id)
                result = {"cleared": True}
        except (JourneyError, SessionError, ReportError, OSError, sqlite3.Error) as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2))
        return 0
    if args.command == "dashboard":
        if args.demo:
            if args.session:
                parser.error("--demo cannot select a saved session")
            ui.emit(render_demo(args.demo, theme=ui.theme))
            return 0
        if not args.once and not sys.stdin.isatty():
            parser.error("Interactive dashboard needs a terminal. Use --once or --demo.")
        return run_dashboard(SessionStore(args.db or default_db()), selected=args.session, once=args.once, console=ui)
    if args.command == "simulate":
        print(json.dumps(simulate(args.scenario), indent=2))
        return 0
    if args.command in {"session", "history", "report"}:
        store = SessionStore(args.db or default_db())
        try:
            if args.command == "history":
                result = store.history()
            elif args.command == "report":
                result = store.report(args.id)
            elif args.operation == "start":
                result = {"session_id": store.start()}
            elif args.operation == "add":
                result = {"snapshot": store.add(args.id, load_feasibility(args.file))}
            elif args.operation == "finish":
                store.finish(args.id)
                result = {"closed": True}
            elif args.operation == "delete":
                if not args.yes:
                    parser.error("Deletion requires --yes")
                store.delete(args.id)
                result = {"deleted": True}
            else:
                if not args.yes:
                    parser.error("Purging requires --yes")
                result = {"deleted_sessions": store.purge_expired()}
        except (SessionError, JourneyError, ReportError, OSError, sqlite3.Error) as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2))
        return 0
    if args.command == "feasibility":
        try:
            result = load_feasibility(args.file)
        except ReportError as exc:
            parser.error(str(exc))
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print("Saaya | Aggregate sensor feasibility (unverified snapshot)")
            wifi, ble = result["wifi"], result["ble"]
            print("Wi-Fi:", wifi["status"])
            if wifi["status"] == "completed":
                print("Cached access-point results:", wifi["cached_access_points"])
                print("Results at most 60 seconds old:", wifi["fresh_access_points"])
            print("BLE:", ble["status"])
            if ble["status"] == "completed":
                print("Advertisement events in 10 seconds:", ble["advertisement_events"])
            print("Events are not distinct devices; no count establishes safety or following.")
        return 0
    if args.command == "doctor":
        if args.check_wifi != args.yes:
            parser.error("One cache read processes Wi-Fi addresses in memory. Use --check-wifi --yes together.")
        report = diagnose()
        if args.companion_report:
            try:
                report["companion"] = load_report(args.companion_report)
            except ReportError as exc:
                parser.error(str(exc))
        if args.check_wifi:
            report["mode"] = "wifi_readiness"
            report["sensor_data_collected"] = None
            report["identifiers_retained"] = False
            report["wifi_readiness"] = readiness()
            if report["wifi_readiness"]["status"] != "unavailable":
                report["sensor_data_collected"] = True
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            ui.emit(ui.theme.title("Capability prerequisites"))
            for check in report["checks"]:
                ui.emit(ui.theme.status(check["name"], check["status"], check["detail"]))
                ui.emit("")
            if args.check_wifi:
                wifi = report["wifi_readiness"]
                ui.emit(ui.theme.status("Wi-Fi check", wifi["status"], wifi["detail"]))
            if "companion" in report:
                companion = report["companion"]
                ui.emit("\n" + ui.theme.section("Imported Android report"))
                ui.say("Unverified local snapshot. " + f"API level: {companion['android_api']}")
                for key, available in companion["features"].items():
                    ui.say(f"{key}  {'declared' if available else 'not declared'}")
                for key, state in companion["permissions"].items():
                    ui.say(f"{key}  {state}")
            ui.say("\n" + report["limitation"], "muted")
        if args.check_wifi and report["wifi_readiness"]["status"] != "ready":
            return 1
        return 0
    return 2
