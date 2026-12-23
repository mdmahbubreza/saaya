"""End-to-end terminal and portable install checks. All storage is disposable."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from saaya import __version__
from saaya.cli import main
from saaya.dashboard import run_dashboard
from saaya.installer import destination, package_program, uninstall
from saaya.sessions import SessionStore


class TerminalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = SessionStore(self.root / "local.sqlite3")
        self.output = []

    def menu(self, *answers):
        iterator = iter(answers)
        def read(_):
            try:
                return next(iterator)
            except StopIteration:
                raise EOFError
        return run_dashboard(self.store, read=read, write=self.output.append)

    def test_interactive_default(self):
        with patch("sys.stdin.isatty", return_value=True), patch("sys.stdout.isatty", return_value=True), \
                patch("saaya.cli.run_dashboard", return_value=0) as run:
            self.assertEqual(main([]), 0)
            run.assert_called_once()

    def test_noninteractive_help_does_not_read_input(self):
        text = io.StringIO()
        with contextlib.redirect_stdout(text), patch("builtins.input", side_effect=AssertionError):
            self.assertEqual(main([]), 0)
        self.assertIn("usage: saaya", text.getvalue())

    def test_no_sensor_trip_and_export(self):
        dest = self.root / "trip.json"
        with patch("subprocess.run", side_effect=AssertionError):
            self.assertEqual(self.menu("s", "j", "1", "20", "", "y", "f", "e", str(dest), "q"), 0)
        doc = json.loads(dest.read_text())
        self.assertEqual(doc["journey"]["mode"], "walking")
        self.assertEqual(doc["journey"]["duration_minutes"], 20)
        self.assertIsNone(doc["journey"]["distance_m"])
        self.assertNotIn("session", doc)
        self.assertEqual(doc["analysis"]["snapshot_count"], 0)
        self.assertIsNotNone(self.store.history()[0]["closed_at"])

    def test_cancel_replace_and_interrupted_edit_preserve_context(self):
        sid = self.store.start()
        original = self.store.set_journey(sid, "cycling", 10, 500)
        self.menu("o", "1", "j", "1", "0", "0", "n", "j", "1", "10")
        self.assertEqual(self.store.journey(sid), original)

    def test_invalid_input_cannot_create_context(self):
        self.menu("s", "j", "0", "j", "1", "1441", "", "j", "1", "", "-1", "", "q")
        self.assertIsNone(self.store.journey(self.store.history()[0]["id"]))
        self.assertIn("Invalid mode. Journey unchanged.", self.output)

    def test_export_requires_selection_and_never_replaces(self):
        dest = self.root / "trip.csv"
        self.menu("e", "s", "e", "bad.txt", "e", str(dest), "q")
        self.assertIn("Select a session first.", self.output)
        self.assertIn("Choose a .json or .csv file.", self.output)
        self.assertIn("journey_mode", dest.read_text())
        dest.write_text("preserve")
        self.menu("o", "1", "e", str(dest), "q")
        self.assertEqual(dest.read_text(), "preserve")


class PackagingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.prefix = self.root / "com.termux/files/usr"
        env = patch.dict(os.environ, HOME=str(self.root), PREFIX=str(self.prefix),
                         XDG_DATA_HOME=str(self.root / "data"))
        env.start()
        self.addCleanup(env.stop)
        self.target = self.prefix / "bin" / "saaya"

    def run_cli(self, *args, status=0):
        result = subprocess.run(args, cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout.strip()

    def test_portable_install_upgrade_and_remove(self):
        archive = self.root / "saaya.pyz"
        package_program(archive, portable=True)
        self.assertEqual(destination(), self.target)
        self.run_cli(sys.executable, "-I", archive, "install")
        archive.unlink()
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.run_cli(self.target, "--version"), __version__)
        sid = json.loads(self.run_cli(self.target, "session", "start"))["session_id"]
        self.run_cli(self.target, "install")
        self.assertEqual(json.loads(self.run_cli(self.target, "history"))[0]["id"], sid)
        self.run_cli(self.target, "uninstall", status=2)
        self.run_cli(self.target, "uninstall", "--yes")
        self.assertFalse(self.target.exists())
        self.assertEqual(SessionStore(self.root / "data/saaya/sessions.sqlite3").history()[0]["id"], sid)

    def test_deterministic_and_code_only(self):
        first, second = self.root / "one", self.root / "two"
        self.assertEqual(package_program(first, portable=True), package_program(second, portable=True))
        with ZipFile(first) as package:
            sources = Path(__file__).resolve().parents[1] / "saaya"
            expected = {"saaya/" + path.name for path in sources.glob("*.py")}
            self.assertEqual(set(package.namelist()), expected | {"__main__.py"})
        with self.assertRaises(ValueError):
            package_program(first, portable=True)

    def test_no_foreign_command_or_symlink_replacement(self):
        self.target.parent.mkdir(parents=True)
        other = self.root / "other"
        other.write_text("keep")
        self.target.symlink_to(other)
        for linked in [True, False]:
            if not linked:
                self.target.unlink()
                self.target.write_text("keep")
            with self.assertRaises(ValueError):
                package_program(self.target)
            with self.assertRaises(ValueError):
                uninstall()
            self.assertEqual(self.target.read_text(), "keep")
            self.assertEqual(self.target.is_symlink(), linked)

    def test_failed_staging_does_not_damage_install(self):
        package_program(self.target)
        original = self.target.read_bytes()
        with patch("saaya.installer.subprocess.run") as run:
            run.return_value.returncode = 1
            with self.assertRaises(ValueError):
                package_program(self.target)
        self.assertEqual(self.target.read_bytes(), original)

    def test_unrelated_prefix_uses_private_home(self):
        with patch.dict(os.environ, PREFIX="/usr"):
            self.assertEqual(destination(), self.root / ".local/bin/saaya")
