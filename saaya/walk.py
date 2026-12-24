"""User-led, foreground journey checks. Only aggregate summaries can be saved."""
from collections import deque
import os
import secrets
import select
import sys
import sqlite3
import time

from . import wifi, sensors
from .companion import ReportError
from .terminal import Console, Theme, result_role

GAP = 90
WINDOW = 20 * 60
MAX_CHECKS = 50
MAX_SECONDS = 2 * 60 * 60
AUTO_INTERVAL = 120
AUTO_ATTEMPTS = 10
AUTO_LIMIT = 20 * 60
LIMITATION = "No result establishes following or safety. A router, shared transport or your own hotspot can repeat."
HELP = ("If you feel unsafe, move to a safe public place and contact someone you trust "
        "or local emergency services. Do not wait for more samples. Saaya contacts nobody.")
TRACKERS = ("On supported Android phones, search Settings for Unknown tracker alerts. "
            "Open an alert to review it, or use Scan now. A nearby tracker may simply be misplaced. "
            "Saaya cannot read those alerts or scan for Bluetooth trackers.")
FIELDS = {"check_ins", "concerns", "wifi_samples", "comparisons", "repeat_windows"}


def validate_summary(value):
    if (not isinstance(value, dict) or value.keys() != FIELDS or
            any(type(n) is not int or not 0 <= n <= MAX_CHECKS for n in value.values()) or
            not 1 <= value["check_ins"] + value["wifi_samples"] <= MAX_CHECKS or
            value["concerns"] > value["check_ins"] or
            not value["repeat_windows"] <= value["comparisons"] <= max(0, value["wifi_samples"] - 2)):
        raise ReportError("Invalid walk summary")
    return value


def render_summary(value, theme=None):
    t = theme or Theme()
    lines = [
        t.section("Walk summary"),
        t.wrap(f"Manual check-ins {value['check_ins']} | Concerns marked {value['concerns']}",
               "warn" if value["concerns"] else None),
        t.wrap(f"Accepted Wi-Fi samples {value['wifi_samples']}", "strong"),
    ]
    if value["repeat_windows"]:
        lines.append(t.wrap(f"Repeated Wi-Fi signal in {value['repeat_windows']} of "
                            f"{value['comparisons']} three-sample comparisons.", "warn"))
    elif value["comparisons"]:
        lines.append(t.wrap(f"No common signal in {value['comparisons']} three-sample "
                            "comparisons. Coverage is limited.", "warn"))
    else:
        lines.append(t.wrap("Insufficient data for a three-sample comparison.", "warn"))
    return "\n".join(lines + [t.wrap(LIMITATION, "muted")])


def has_common_signal(samples):
    first, second, third = (tokens for _, tokens in samples)
    return bool(first & second & third)


class Walk:
    def __init__(self):
        self._key = secrets.token_bytes(32)
        self._recent = deque(maxlen=3)
        self.summary = dict.fromkeys(sorted(FIELDS), 0)

    def full(self):
        return self.summary["check_ins"] + self.summary["wifi_samples"] >= MAX_CHECKS

    def check_in(self, concern):
        if self.full():
            return "Walk full. Save or discard."
        self.summary["check_ins"] += 1
        if concern:
            self.summary["concerns"] += 1
            return HELP
        return "Manual check-in recorded."

    def compare(self, reader, *, automatic=False):
        if self.full():
            return "Walk full. Save or discard."
        try:
            when, tokens = reader(self._key)
        except wifi.Unavailable as error:
            if automatic and not isinstance(error, wifi.NoResults):
                raise
            return f"Skipped. {error}"
        if len(tokens) < 3:
            return "Skipped. Need at least three different fresh Wi-Fi access points."
        if self._recent and when - self._recent[-1][0] < GAP:
            return "Skipped. Samples must be at least 90 seconds apart."
        while self._recent and when - self._recent[0][0] > WINDOW:
            self._recent.popleft()
        # Compare with the previous two stops, including possible returns to the first.
        for _, prior in list(self._recent)[-2:]:
            if 3 * len(tokens & prior) > len(tokens | prior):
                return "Skipped. Wi-Fi surroundings are too similar to a recent sample."
        self._recent.append((when, tokens))
        self.summary["wifi_samples"] += 1
        if len(self._recent) < 3:
            return f"Accepted {len(self._recent)}/3 samples in the current window."
        self.summary["comparisons"] += 1
        if has_common_signal(self._recent):
            self.summary["repeat_windows"] += 1
            return "REVIEW | A Wi-Fi signal appeared at all three samples. " + LIMITATION
        return "No common signal across the last three samples. Coverage is limited."

    def clear(self):
        self._recent.clear()
        self._key = b""


def demo(theme=None):
    t = theme or Theme()
    walk = Walk()
    lines = [t.title("SYNTHETIC WALK"), t.wrap("No radio or storage access", "muted")]
    for n in range(3):
        sample = frozenset((0, 2*n+1, 2*n+2))
        msg = walk.compare(lambda _, i=n, s=sample: (i * GAP, s))
        lines.append(t.wrap(msg, result_role(msg)))
    walk.clear()
    return "\n".join(lines)


def _clock():
    try:
        return wifi.boot_time() / 1_000_000
    except wifi.Unavailable:
        return time.monotonic()


def _stop_requested(seconds):
    # Keep the terminal in normal line mode. Recheck boot time after sleep.
    if os.tcgetpgrp(sys.stdin.fileno()) != os.getpgrp():
        raise OSError("Inactive terminal")
    if select.select([sys.stdin], [], [], seconds)[0]:
        if sys.stdin.readline() == "":
            raise EOFError
        return True
    return False


def _automatic(walk, *, walk_end, read, write, reader, clock, wait, ui):
    write("AUTO | Up to 10 Wi-Fi cache reads within 20 minutes. "
          "First read now, then about every 2 minutes. "
          "Addresses are compared temporarily in memory. No location check. "
          "Keep Termux open. Press Enter to stop. " + LIMITATION)
    if read("Start timed checks? [y/N]: ").strip().lower() != "y":
        write("Automatic checks canceled.")
        return
    start = clock()
    end = min(walk_end, start + AUTO_LIMIT)
    due = start
    attempts = 0
    accepted = walk.summary["wifi_samples"]
    try:
        while attempts < AUTO_ATTEMPTS and not walk.full():
            now = clock()
            if now >= end or now < start:
                write("Time limit reached or clock changed.")
                break
            if now < due:
                ui.progress(min(due - now, end - now))
                if wait(min(5, due - now, end - now)):
                    break
                continue
            if now - due > 30:
                write("Timer delayed. Start again when the terminal is active.")
                break
            if wait(0):
                break
            attempts += 1
            ui.say(f"AUTO {attempts}/{AUTO_ATTEMPTS} | Reading cache", "heading")
            ui.say(ui.theme.bar(attempts, AUTO_ATTEMPTS) + f" {attempts}/{AUTO_ATTEMPTS} attempts", "brand")
            write(walk.compare(reader, automatic=True))
            due = clock() + AUTO_INTERVAL
            if attempts == AUTO_ATTEMPTS or walk.full() or due >= end:
                break
            write("Next check in 2 min. Press Enter to stop.")
    except wifi.Unavailable as exc:
        write(f"Wi-Fi unavailable. {exc}")
    except KeyboardInterrupt:
        write("Timer interrupted.")
    except (OSError, ValueError, AttributeError):
        write("Automatic checks require an active terminal.")
    finally:
        ui.finish_progress()
        count = walk.summary["wifi_samples"] - accepted
        write(f"Auto stopped. Accepted {count} of {attempts} attempts.")


WALK_MENU = (
    ("A", "Auto monitoring"), ("W", "Wi-Fi stop"),
    ("C", "Check in"), ("!", "Mark concern"),
    ("R", "Review"), ("T", "Tracker help"),
    ("M", "Sensor context"),
    ("S", "Save and end"), ("Q", "Discard"),
)


def run_walk(store, *, read=None, write=None, reader=None, clock=_clock,
             auto=False, wait=_stop_requested, console=None):
    walk = Walk()
    start = clock()
    ui = console or Console(read=read, write=write)
    read = ui.ask

    def write(message):
        ui.say(message, result_role(message))

    ui.emit(ui.theme.title("Foreground walk"))
    ui.say("Nothing saved yet", "muted")
    ui.say(HELP, "warn")
    write("Use the controls only when stopped somewhere safe.")
    try:
        while True:
            if auto:
                action, auto = "a", False
            else:
                ui.emit("\n" + ui.theme.section("Walk actions") + "\n" +
                        ui.theme.menu(WALK_MENU))
                action = read("Walk: ").strip().lower()
            if action == "q":
                return None
            if action == "t":
                write(TRACKERS)
            elif action == "m":
                sensors.interactive(ui)
            elif action == "r":
                ui.emit(render_summary(walk.summary, theme=ui.theme))
            elif action == "s":
                if not (walk.summary["check_ins"] or walk.summary["wifi_samples"]):
                    write("Nothing to save.")
                    continue
                ui.emit(render_summary(walk.summary, theme=ui.theme))
                if read("Save counts as a new closed local session? [y/N]: ").strip().lower() == "y":
                    try:
                        sid = store.start(walk=walk.summary)
                    except (OSError, sqlite3.Error, ValueError) as exc:
                        write(f"Could not save. {exc} Review or retry before leaving.")
                        continue
                    write(f"Saved walk {sid}")
                    return sid
            elif action in ("c", "!", "w", "a"):
                if clock() - start >= MAX_SECONDS or walk.full():
                    walk.clear()
                    write("Walk limit reached. Save or discard.")
                    if action == "!":
                        write(HELP)
                    continue
                if action == "a":
                    _automatic(walk, walk_end=start + MAX_SECONDS, read=read, write=write,
                               reader=reader or wifi.sample, clock=clock, wait=wait, ui=ui)
                    ui.emit(render_summary(walk.summary, theme=ui.theme))
                    continue
                if action != "w":
                    write(walk.check_in(action == "!"))
                    continue
                write("One Termux:API cache read. Wi-Fi addresses are compared temporarily in memory. "
                      "No identifiers are displayed or saved. " + LIMITATION)
                if read("At a new stop and want to check Wi-Fi? [y/N]: ").strip().lower() == "y":
                    if clock() - start >= MAX_SECONDS:
                        walk.clear()
                        write("Walk expired. Save or discard.")
                    else:
                        write(walk.compare(reader or wifi.sample))
            else:
                write("Choose a listed key.")
    except (EOFError, KeyboardInterrupt):
        write("Walk interrupted.")
        return None
    finally:
        walk.clear()
