"""Visual regressions and accessibility checks without real hardware."""

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from saaya.cli import main
from saaya.dashboard import DASHBOARD_MENU, render_dashboard, render_demo, run_dashboard
from saaya.sessions import SessionStore
from saaya.terminal import Console, Theme, safe_text, result_role
from saaya.walk import WALK_MENU, run_walk

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


class TerminalPresentationTests(unittest.TestCase):
    def test_colour_detection(self):
        tty = Mock()
        tty.isatty.return_value = True
        self.assertTrue(Theme.detect(stream=tty, env={"TERM": "xterm-256color"}).color)
        for env in ({}, {"TERM": "dumb"}, {"TERM": "xterm", "NO_COLOR": ""}):
            self.assertFalse(Theme.detect(stream=tty, env=env).color)
        self.assertFalse(Theme.detect(stream=tty, env={"TERM": "xterm"}, plain=True).color)
        tty.isatty.return_value = False
        self.assertFalse(Theme.detect(stream=tty, env={"TERM": "xterm"}).color)

    def test_responsive_layouts(self):
        for width in (24, 32, 40, 54, 76):
            for color in (True, False):
                t = Theme(width=width, color=color)
                for output in (render_dashboard([], theme=t), render_demo("stale", theme=t),
                               t.menu(DASHBOARD_MENU), t.menu(WALK_MENU),
                               t.status("ble_bridge", "report_import_only", "Saved reports only.")):
                    self.assertTrue(all(len(line) <= width for line in ANSI.sub("", output).splitlines()),
                                    (width, output))
                for key, label in DASHBOARD_MENU + WALK_MENU:
                    self.assertIn(f"[{key}]", ANSI.sub("", t.menu(((key, label),))))

    def test_color_and_plain_same_information(self):
        colored = render_demo("mixed", theme=Theme(color=True, width=54))
        plain = render_demo("mixed", theme=Theme(color=False, width=54))
        self.assertIn("\x1b[", colored)
        self.assertEqual(ANSI.sub("", colored), plain)
        self.assertNotIn("\x1b", plain)

    def test_technical_success_and_warning(self):
        t = Theme(color=True, width=54)
        self.assertIn("\x1b[1;32m", t.status("wifi", "command_present", "Permission unverified."))
        self.assertIn("\x1b[1;33m", t.status("wifi", "sparse", "Fewer than three usable results."))
        self.assertIn("\x1b[1;31m", t.status("wifi", "unavailable", "No cache."))
        self.assertEqual(result_role("REVIEW | Signal repeated."), "warn")
        self.assertEqual(result_role("No common signal across the last three samples."), "warn")
        self.assertEqual(result_role("Accepted 1/3 samples"), "ok")

    def test_terminal_control_injection_prevented(self):
        hostile = "File\x1b[2J\x07\x9balert\r\u202e"
        self.assertEqual(safe_text(hostile), "File?[2J??alert??")
        self.assertNotIn("\x1b[2J", Theme(color=True).wrap(hostile, "error"))

    def test_countdown_and_bar(self):
        for width in (24, 40, 54):
            t = Theme(width=width)
            self.assertIn("02:00", t.countdown(119.7))
            self.assertIn("00:00", t.countdown(-1))
            self.assertLessEqual(len(t.countdown(120)), width)
            self.assertLessEqual(len(t.bar(3, 10)), width)

    def test_live_status_erases_own_line(self):
        out = io.StringIO()
        out.isatty = lambda: True
        with contextlib.redirect_stdout(out):
            ui = Console(theme=Theme(color=True, width=40))
            ui.progress(120)
            ui.progress(115)
            ui.say("Stopped")
        value = out.getvalue()
        self.assertIn("02:00", value)
        self.assertIn("01:55", value)
        self.assertTrue(value.endswith("Stopped\n"))
        self.assertIn("\r\x1b[2KStopped", value)

    def test_plain_console_does_not_emit_live_updates(self):
        out = []
        ui = Console(theme=Theme(color=False, width=40), write=out.append)
        ui.progress(120)
        ui.progress(115)
        ui.say("Stopped")
        self.assertEqual(out, ["Stopped"])

    def test_json_stdout_without_escapes_even_in_color_terminal(self):
        class TTY(io.StringIO):
            def isatty(self):
                return True
        output = TTY()
        with contextlib.redirect_stdout(output), patch.dict("os.environ", {"TERM": "xterm"}):
            main(["doctor", "--json"])
        self.assertNotIn("\x1b", output.getvalue())
        self.assertIn("checks", json.loads(output.getvalue()))

    def test_cli_plain_flag(self):
        output = io.StringIO()
        output.isatty = lambda: True
        with contextlib.redirect_stdout(output), patch.dict("os.environ", {"TERM": "xterm"}):
            main(["--plain", "walk", "--demo"])
        self.assertNotIn("\x1b", output.getvalue())
        self.assertIn("SYNTHETIC WALK", output.getvalue())

    def test_automatic_rendering_retains_schedule(self):
        now = [0]
        times = []
        def sample(_):
            n = len(times)
            times.append(now[0])
            return now[0], frozenset((0, n * 2 + 1, n * 2 + 2))
        def wait(sec):
            now[0] += sec
            return False
        output = []
        with tempfile.TemporaryDirectory() as tmp:
            store = SessionStore(Path(tmp) / "test.db")
            ui = Console(theme=Theme(color=True, width=40),
                         read=Mock(side_effect=["y", "s", "y"]), write=output.append)
            sid = run_walk(store, auto=True, reader=sample, clock=lambda: now[0],
                           wait=wait, console=ui)
            self.assertEqual(store.report(sid)["walk"]["wifi_samples"], 10)
        self.assertEqual(times, list(range(0, 1200, 120)))
        self.assertIn("10/10 attempts", ANSI.sub("", " ".join(output)))
        self.assertIn("\x1b[1;33mREVIEW", " ".join(output))

    def test_nested_walk_menu_has_single_layer_color(self):
        output = []
        with tempfile.TemporaryDirectory() as tmp:
            ui = Console(theme=Theme(color=True, width=40),
                         read=Mock(side_effect=["w", "q", "q"]), write=output.append)
            run_dashboard(SessionStore(Path(tmp) / "test.db"), console=ui)
        self.assertNotIn("?[1;36m", " ".join(output))
        self.assertIn("\x1b[1;36m[A]", " ".join(output))
