"""Minimal dependency-free CLI for the first feasibility milestone."""

import argparse
import json
from typing import Optional, Sequence

from . import __version__
from .doctor import diagnose


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="saaya", description="Android safety awareness research")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", help="Check local prerequisites without collecting sensor data")
    doctor.add_argument("--json", action="store_true", help="Print machine-readable diagnostics")
    args = parser.parse_args(argv)
    if args.command == "doctor":
        report = diagnose()
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Saaya {__version__} | Capability prerequisites")
            print("-" * 54)
            for check in report["checks"]:
                print(f"{check['name']:<14} {check['status']:<18} {check['detail']}")
            print("\n" + report["limitation"])
        return 0
    return 2
