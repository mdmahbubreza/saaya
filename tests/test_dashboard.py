import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from saaya.cli import main
from saaya.dashboard import render_demo, run_dashboard
from saaya.notifications import CONTENT, TITLE, notify_review
from saaya.sessions import SessionStore
from saaya.simulation import _snapshot


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "db.sqlite3"
        self.store = SessionStore(self.path)
        self.output = []

    def run_menu(self, inputs, **options):
        commands = iter(inputs)
        def read(_):
            try:
                return next(commands)
            except StopIteration:
                raise EOFError
        return run_dashboard(self.store, read=read, write=self.output.append, **options)

    def test_once_read_only_no_database_created(self):
        self.assertEqual(self.run_menu([], once=True), 0)
        self.assertFalse(self.path.exists())
        self.assertIn("No session selected", "\n".join(self.output))

    def test_missing_selected_session_returns_error(self):
        self.assertEqual(self.run_menu([], once=True, selected="missing"), 2)
        self.assertFalse(self.path.exists())
        self.assertIn("Selected session no longer exists.", self.output)

    def test_noninteractive_requires_explicit_preview(self):
        with patch("sys.stdin.isatty", return_value=False), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            main(["--db", str(self.path), "dashboard"])
        self.assertEqual(caught.exception.code, 2)
        self.assertFalse(self.path.exists())

    def test_demo_no_database(self):
        self.assertIn("SYNTHETIC DEMO", render_demo("mixed"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--db", str(self.path), "dashboard", "--demo", "empty"]), 0)
        self.assertFalse(self.path.exists())

    def test_start_import_finish(self):
        report = Path(self.temp.name) / "report.json"
        report.write_text(json.dumps(_snapshot((7, 4), 9)))
        self.assertEqual(self.run_menu(["s", "i", str(report), "f", "q"]), 0)
        history = self.store.history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["snapshot_count"], 1)
        self.assertIsNotNone(history[0]["closed_at"])
        self.assertIn("9 / 9 / 9", "\n".join(self.output))

    def test_cancel_delete_preserves_session(self):
        sid = self.store.start()
        self.run_menu(["o", "1", "d", "no", "q"])
        self.assertEqual(self.store.history()[0]["id"], sid)
        self.assertIn("Deletion canceled.", self.output)

    def test_confirm_delete(self):
        sid = self.store.start()
        self.run_menu(["d", "DELETE", "q"], selected=sid)
        self.assertEqual(self.store.history(), [])

    def test_reminder_requires_explicit_confirmation(self):
        sid = self.store.start()
        notifier = Mock(return_value="request result")
        self.run_menu(["n", "n", "q"], selected=sid, notify=notifier)
        notifier.assert_not_called()
        self.run_menu(["n", "y", "q"], selected=sid, notify=notifier)
        notifier.assert_called_once()

    def test_no_notice_no_notification(self):
        sid = self.store.start()
        self.store.add(sid, _snapshot((2, 1), 7))
        notifier = Mock()
        self.run_menu(["n", "q"], selected=sid, notify=notifier)
        notifier.assert_not_called()

    def test_eof_keeps_open_session(self):
        self.run_menu(["s"])
        self.assertIsNone(self.store.history()[0]["closed_at"])

    def test_failed_test_not_zero(self):
        sid = self.store.start()
        self.store.add(sid, _snapshot(None, None))
        self.run_menu([], once=True, selected=sid)
        output = "\n".join(self.output)
        self.assertIn("NO COMPLETED TESTS", output)
        self.assertIn("not available", output)
        self.assertIn("missing results are not zero", " ".join(output.split()))

    def test_notification_uses_fixed_generic_content(self):
        runner = Mock(return_value=Mock(returncode=0))
        status = notify_review(which=lambda _: "/fake/notify", run=runner)
        self.assertIn("unverified", status)
        runner.assert_called_once_with(
            ["/fake/notify", "--title", TITLE, "--content", CONTENT],
            capture_output=True, text=True, timeout=5, check=False)

    def test_notification_failures(self):
        self.assertIn("unavailable", notify_review(which=lambda _: None))
        runner = Mock(side_effect=subprocess.TimeoutExpired("notify", 5))
        self.assertIn("failed", notify_review(which=lambda _: "/fake/notify", run=runner))
        runner = Mock(return_value=Mock(returncode=1))
        self.assertIn("failed", notify_review(which=lambda _: "/fake/notify", run=runner))


if __name__ == "__main__":
    unittest.main()
