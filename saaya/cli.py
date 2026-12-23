"""Minimal dependency-free CLI for the first feasibility milestone."""

import argparse
import json
from typing import Optional, Sequence

from . import __version__
from .doctor import diagnose
from .companion import load_report, ReportError
from .feasibility import load_feasibility


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="saaya", description="Android safety awareness research")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", help="Check local prerequisites without collecting sensor data")
    doctor.add_argument("--json", action="store_true", help="Print machine-readable diagnostics")
    doctor.add_argument("--companion-report", metavar="FILE", help="Read a user-exported capability report")
    test = commands.add_parser("feasibility", help="Read an aggregate-only sensor test report")
    test.add_argument("file", help="JSON exported by the Android companion")
    test.add_argument("--json", action="store_true", help="Print validated report")
    args = parser.parse_args(argv)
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
        report = diagnose()
        if args.companion_report:
            try:
                report["companion"] = load_report(args.companion_report)
            except ReportError as exc:
                parser.error(str(exc))
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Saaya {__version__} | Capability prerequisites")
            print("-" * 54)
            for check in report["checks"]:
                print(f"{check['name']:<14} {check['status']:<18} {check['detail']}")
            if "companion" in report:
                companion = report["companion"]
                print("\nImported Android report (unverified local snapshot)")
                print(f"API level: {companion['android_api']}")
                for key, available in companion["features"].items():
                    print(f"{key:<16} {'declared' if available else 'not declared'}")
                for key, state in companion["permissions"].items():
                    print(f"{key:<16} {state}")
            print("\n" + report["limitation"])
        return 0
    return 2
