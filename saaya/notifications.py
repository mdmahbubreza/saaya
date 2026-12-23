"""Explicit, local data-quality reminders. No emergency or external messaging."""

import shutil
import subprocess

TITLE = "Saaya - data quality"
CONTENT = "Review the session notices in Termux. Observations do not establish safety or following."


def notify_review(*, which=None, run=None):
    """Request an Android notification; OS delivery remains unverified."""
    which = shutil.which if which is None else which
    run = subprocess.run if run is None else run
    executable = which("termux-notification")
    if not executable:
        return "Notification helper unavailable. Review notices in the terminal."
    try:
        result = run([executable, "--title", TITLE, "--content", CONTENT],
                     capture_output=True, text=True, timeout=5, check=False)
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return "Notification request failed. Review notices in the terminal."
    if result.returncode != 0:
        return "Notification request failed. Review notices in the terminal."
    return "Notification helper returned success; Android delivery is unverified."
