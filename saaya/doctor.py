"""Check integration prerequisites without accessing wireless or location data."""

import os
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from typing import Callable, Optional


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str


COMMANDS = (
    ("wifi", "termux-wifi-scaninfo", "Wi-Fi cache for walk mode"),
    ("location", "termux-location", "Own-location interface"),
    ("motion", "termux-sensor", "Short linear acceleration sample"),
    ("cellular", "termux-telephony-cellinfo", "Aggregate cellular context"),
    ("notification", "termux-notification", "Notification interface"),
    ("vibration", "termux-vibrate", "Vibration command (unused by Saaya)"),
)


def android_api_level(which: Callable[[str], Optional[str]] = shutil.which) -> Optional[int]:
    executable = which("getprop")
    if not executable:
        return None
    try:
        value = subprocess.run(
            [executable, "ro.build.version.sdk"],
            capture_output=True, text=True, timeout=3, check=True,
        ).stdout.strip()
        return int(value) if value.isdecimal() and 1 <= int(value) <= 1000 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def diagnose(
    *,
    env=None,
    which: Callable[[str], Optional[str]] = shutil.which,
    read_api: Optional[Callable[[], Optional[int]]] = None,
) -> dict:
    env = os.environ if env is None else env
    prefix = env.get("PREFIX", "")
    termux = bool(env.get("TERMUX_VERSION")) or prefix.endswith("/com.termux/files/usr")
    api = android_api_level(which) if read_api is None else read_api()
    checks = [
        Check("python", "available" if sys.version_info >= (3, 10) else "unsupported",
              ".".join(map(str, sys.version_info[:3]))),
        Check("termux", "detected" if termux else "not_detected",
              "Environment marker only; not a hardware or permission check."),
        Check("android_api", "detected" if api is not None else "unknown",
              str(api) if api is not None else "API level unavailable."),
    ]
    checks.append(Check("terminal", "available", "Sessions, journeys, demos and exports work without add-ons."))
    for name, command, label in COMMANDS:
        present = bool(which(command))
        checks.append(Check(name, "command_present" if present else "command_missing",
                            f"Optional {label}. Permissions unverified."))
    checks.append(Check("ble_bridge", "report_import_only",
                        "Optional Android companion aggregate report via sensors --ble-report. No terminal BLE scanning."))
    return {
        "schema_version": 1,
        "mode": "prerequisite_check",
        "sensor_data_collected": False,
        "checks": [asdict(check) for check in checks],
        "limitation": "Command availability is not proof of sensor access or personal safety.",
    }
