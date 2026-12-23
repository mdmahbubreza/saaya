"""Timer tests with simulated time, no real Wi-Fi or sleeping."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from saaya.cli import main
from saaya.sessions import SessionStore
from saaya.walk import run_walk, MAX_SECONDS
from saaya.wifi import NoResults, Unavailable


class AutomaticWalkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = SessionStore(Path(tmp.name) / "walk.db")
        self.now = 0
        self.times = []
        self.output = []

    def wait(self, seconds):
        self.now += seconds
        return False

    def sample(self, key):
        n = len(self.times)
        self.times.append(self.now)
        return self.now, frozenset([0, n*2+1, n*2+2])

    def run_menu(self, answers, *, reader=None, wait=None, auto=True):
        return run_walk(self.store, read=Mock(side_effect=answers), write=self.output.append,
                        clock=lambda: self.now, auto=auto, wait=wait or self.wait,
                        reader=reader or self.sample)

    def test_decline_and_default_are_inert(self):
        self.run_menu(["", "q"])
        self.run_menu(["a", "no", "q"], auto=False)
        self.run_menu(["q"], auto=False)
        self.assertFalse(self.times)
        self.assertFalse(self.store.path.exists())

    def test_one_consent_ten_samples_then_save(self):
        sid = self.run_menu(["y", "s", "y"])
        self.assertEqual(self.times, list(range(0, 1200, 120)))
        self.assertIn("REVIEW", " ".join(self.output))
        self.assertEqual(self.store.report(sid)["walk"], dict(check_ins=0, concerns=0,
                         wifi_samples=10, comparisons=8, repeat_windows=8))

    def test_enter_stops_and_restart_requires_consent(self):
        self.run_menu(["a", "y", "a", "n", "q"], auto=False, wait=lambda sec: sec > 0)
        self.assertEqual(self.times, [0])
        self.assertFalse(self.store.path.exists())

    def test_pending_stop_prevents_read(self):
        self.run_menu(["y", "q"], wait=lambda _: True)
        self.assertEqual(self.times, [])

    def test_suspend_no_catch_up(self):
        def suspended(seconds):
            if seconds:
                self.now += 180
        self.run_menu(["y", "q"], wait=suspended)
        self.assertEqual(self.times, [0])
        self.assertIn("Timer delayed", " ".join(self.output))

    def test_interrupt_returns_to_walk(self):
        def interrupted(seconds):
            if seconds:
                raise KeyboardInterrupt
        sid = self.run_menu(["y", "c", "s", "y"], wait=interrupted)
        self.assertEqual(self.times, [0])
        self.assertEqual(self.store.report(sid)["walk"]["check_ins"], 1)

    def test_eof_and_inactive_terminal(self):
        self.run_menu(["y"], wait=Mock(side_effect=EOFError))
        self.run_menu(["y", "q"], wait=Mock(side_effect=OSError))
        self.assertFalse(self.times)
        self.assertFalse(self.store.path.exists())

    def test_hard_failure_returns_to_manual(self):
        reader = Mock(side_effect=Unavailable("Permission denied"))
        sid = self.run_menu(["y", "!", "s", "y"], reader=reader)
        reader.assert_called_once()
        self.assertEqual(self.store.report(sid)["walk"]["wifi_samples"], 0)

    def test_empty_or_repeated_cache_does_not_create_repeat(self):
        reader = Mock(side_effect=[NoResults("Empty cache")] + [
            (120*i, frozenset({1, 2, 3})) for i in range(1, 10)])
        sid = self.run_menu(["y", "s", "y"], reader=reader)
        self.assertEqual(reader.call_count, 10)
        self.assertEqual(self.store.report(sid)["walk"]["wifi_samples"], 1)
        self.assertNotIn("REVIEW", " ".join(self.output))

    def test_limit_clips_slow_reads(self):
        def slow(key):
            result = self.sample(key)
            self.now += 20
            return result
        self.run_menu(["y", "q"], reader=slow)
        self.assertLess(len(self.times), 10)
        self.assertLess(max(self.times), 1200)

    def test_existing_walk_limits(self):
        self.run_menu(["c"] * 49 + ["a", "y", "q"], auto=False)
        self.assertEqual(self.times, [0])
        self.times.clear()
        def late_consent(_):
            self.now = MAX_SECONDS
            return "y"
        replies = iter([late_consent, lambda _: "q"])
        run_walk(self.store, read=lambda p: next(replies)(p), write=self.output.append,
                 reader=self.sample, auto=True, clock=lambda: self.now, wait=self.wait)
        self.assertFalse(self.times)

    def test_cli_refuses_redirected_and_demo(self):
        with patch("sys.stdin.isatty", return_value=False), patch("saaya.cli.run_walk") as walk, \
                contextlib.redirect_stderr(io.StringIO()):
            for args in (["walk", "--auto"], ["walk", "--demo", "--auto"]):
                with self.assertRaises(SystemExit):
                    main(args)
            walk.assert_not_called()
