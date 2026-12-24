"""Terminal presentation only. No radio access, persistence or extra dependencies."""

import math
import os
import shutil
import sys
import textwrap
import unicodedata

from . import __version__

# Conventional ANSI terminal colours work with user-selected light/dark themes.
PALETTE = {
    "brand": "1;36",
    "heading": "1;36",
    "key": "1;36",
    "ok": "1;32",
    "warn": "1;33",
    "error": "1;31",
    "muted": "2",
    "strong": "1",
}
ART = (
    r"  ____       _       _    __   __    _",
    r" / ___|     / \     / \   \ \ / /   / \ ",
    r" \___ \    / _ \   / _ \   \ V /   / _ \ ",
    r"  ___) |  / ___ \ / ___ \   | |   / ___ \ ",
    r" |____/  /_/   \_\ /_/   \_\  |_|  /_/   \_\ ",
)


def safe_text(value):
    """Prevent user-controlled text from writing terminal control sequences."""
    return "".join(c if c == "\n" or unicodedata.category(c) not in ("Cc", "Cf")
                   else "?" for c in str(value))


def current_width():
    # Leave one cell free so terminals do not wrap a full-width status update.
    return max(1, min(76, shutil.get_terminal_size((55, 24)).columns - 1))


class Theme:
    def __init__(self, *, color=False, width=None):
        self.color = color
        self.width = current_width() if width is None else max(1, width)

    @classmethod
    def detect(cls, *, plain=False, stream=None, env=None, width=None):
        stream = sys.stdout if stream is None else stream
        env = os.environ if env is None else env
        color = not plain and stream.isatty() and env.get("TERM", "") not in ("", "dumb")
        color = color and "NO_COLOR" not in env
        return cls(color=color, width=width)

    def paint(self, text, role=None):
        text = safe_text(text)
        if self.color and role in PALETTE:
            return f"\x1b[{PALETTE[role]}m{text}\x1b[0m"
        return text

    def wrap(self, text, role=None):
        lines = []
        for line in safe_text(text).split("\n"):
            lines.extend(textwrap.wrap(line, width=self.width) or [""])
        return "\n".join(self.paint(line, role) if line else "" for line in lines)

    def rule(self):
        return self.paint("-" * self.width, "muted")

    def title(self, section, *, logo=False):
        lines = []
        if logo and self.width >= max(map(len, ART)):
            lines.extend(self.paint(line.rstrip(), "brand") for line in ART)
        lines.extend([self.wrap(f"SAAYA {__version__} | {section}", "heading"),
                      self.rule()])
        return "\n".join(lines)

    def section(self, name):
        return self.wrap(name.upper(), "heading")

    def menu(self, items):
        """Use a two-column grid only when all labels fit."""
        cells = [(f"[{key}]", label) for key, label in items]
        cell_width = max(len(key) + 1 + len(label) for key, label in cells)
        columns = 2 if cell_width * 2 + 3 <= self.width else 1
        rows = []
        for index in range(0, len(cells), columns):
            row = cells[index:index + columns]
            if columns == 1 and cell_width > self.width:
                key, label = row[0]
                rows.append(self.wrap(f"{key} {label}", "key"))
                continue
            rows.append("   ".join(self.paint(key, "key") + " " +
                                     safe_text(label).ljust(cell_width - len(key) - 1)
                                     for key, label in row).rstrip())
        return "\n".join(rows)

    def bar(self, done, total):
        width = min(16, max(3, self.width - 12))
        filled = max(0, min(width, done * width // max(1, total)))
        return "[" + "#" * filled + "." * (width - filled) + "]"

    def status(self, name, state, detail):
        if state in ("available", "detected", "command_present", "ready", "completed", "granted", "observed"):
            role = "ok"
        elif state in ("unavailable", "unsupported", "error", "permission_denied", "invalid_response", "invalid_report", "timeout"):
            role = "error"
        elif state in ("sparse", "unknown", "not_detected", "not_granted", "not_run", "report_import_only", "command_missing", "requires_companion", "no_usable_data", "partial", "imported", "estimated", "canceled"):
            role = "warn"
        else:
            role = "muted"
        label, status = safe_text(name), state.upper().replace("_", " ")
        if len(label) + len(status) + 3 <= self.width:
            heading = self.paint(label, "strong") + "   " + self.paint(status, role)
        else:
            heading = self.wrap(label, "strong") + "\n" + self.wrap(status, role)
        return heading + "\n" + self.wrap(detail, "muted")

    def countdown(self, seconds):
        remaining = max(0, math.ceil(seconds))
        mins, secs = divmod(remaining, 60)
        label = f"Next {mins:02}:{secs:02} | Enter stops"
        if len(label) > self.width:
            label = f"{mins:02}:{secs:02}"
        return self.paint(label, "brand")


class Console:
    """Output and input adapter. Injected callbacks default to plain text."""

    def __init__(self, *, theme=None, read=None, write=None):
        self.theme = theme or (Theme.detect() if write is None else Theme())
        self._read = input if read is None else read
        self._write = print if write is None else write
        self._live = write is None and self.theme.color and sys.stdout.isatty()
        self._progress = False

    def emit(self, text):
        self.finish_progress()
        self._write(text)

    def say(self, text, role=None):
        self.emit(self.theme.wrap(text, role))

    def ask(self, prompt):
        self.finish_progress()
        return self._read(self.theme.paint(prompt, "key"))

    def progress(self, seconds):
        if self._live:
            # Only overwrite our own status line, never prior results.
            sys.stdout.write("\r\x1b[2K" + self.theme.countdown(seconds))
            sys.stdout.flush()
            self._progress = True

    def finish_progress(self):
        if self._progress:
            sys.stdout.write("\r\x1b[2K")
            sys.stdout.flush()
            self._progress = False


def result_role(message):
    """Classify fixed result messages only; colour never implies personal safety."""
    if message.startswith(("Wi-Fi unavailable.", "Could not save.", "Operation failed:", "Invalid ")):
        return "error"
    if message.startswith(("Skipped.", "REVIEW", "No common signal", "Insufficient", "Timer delayed",
                           "Nothing to save", "Walk limit reached", "Walk expired")):
        return "warn"
    if message.startswith(("Accepted ", "Manual check-in recorded.", "Saved walk", "Session started.",
                           "Session closed.", "Journey saved.", "Summary exported", "Imported snapshot")):
        return "ok"
    return None
