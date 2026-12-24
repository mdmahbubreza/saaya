"""Build and install a source-only Python archive using the standard library."""
import hashlib
from importlib.resources import files
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

from . import __version__


MODULES = (
    "__init__", "__main__", "analysis", "cli", "companion", "dashboard",
    "doctor", "export", "feasibility", "field", "installer", "journey",
    "notifications", "sensors", "sessions", "simulation", "terminal", "walk", "wifi",
)
MARKER = b"# Saaya managed terminal package v1\n"
ENTRY = b"from saaya.cli import main\nraise SystemExit(main())\n"


def destination():
    prefix = os.environ.get("PREFIX", "")
    if prefix.endswith("/com.termux/files/usr") and Path(prefix).is_absolute():
        return Path(prefix) / "bin" / "saaya"
    return Path.home() / ".local" / "bin" / "saaya"


def _write_archive(stream, interpreter):
    # Fixed order, metadata and uncompressed bytes make portable builds reproducible.
    stream.write(b"#!" + interpreter + b"\n" + MARKER)
    package = files("saaya")
    with ZipFile(stream, "w") as archive:
        archive.writestr(ZipInfo("__main__.py"), ENTRY)
        for name in MODULES:
            module = package.joinpath(name + ".py")
            if isinstance(module, Path) and module.is_symlink():
                raise ValueError("Refusing to package a linked source file")
            archive.writestr(ZipInfo("saaya/" + name + ".py"), module.read_bytes())


def _check_target(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Refusing to change a linked or non-regular target")
    with path.open("rb") as stream:
        if not stream.readline(256).startswith(b"#!") or stream.readline(128) != MARKER:
            raise ValueError("An unmanaged command already exists. Keep it or remove it separately.")


def package_program(target, *, portable=False):
    target = Path(target)
    interpreter = b"/usr/bin/env python3" if portable else os.fsencode(sys.executable) + b" -I"
    if not portable and (not Path(sys.executable).is_absolute() or
                         any(c in os.fsencode(sys.executable) for c in b" \t\n\r") or
                         len(interpreter) > 124):
        raise ValueError("Use a shorter absolute Python path without spaces or run python -m saaya")
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
        staged = Path(scratch) / "saaya"
        with staged.open("xb") as stream:
            _write_archive(stream, interpreter)
        staged.chmod(0o700)
        result = subprocess.run(
            [sys.executable, "-I", str(staged), "--version"],
            cwd=scratch, capture_output=True, text=True, timeout=15, check=False,
        )
        if result.returncode or result.stdout.strip() != __version__:
            raise ValueError("Package startup check failed. Existing installation unchanged.")
        digest = hashlib.sha256(staged.read_bytes()).hexdigest()
        try:
            os.link(staged, target)
        except FileExistsError:
            if portable:
                raise ValueError("Build destination already exists. Choose a new file.") from None
            _check_target(target)
            os.replace(staged, target)
    return digest


def uninstall():
    target = destination()
    _check_target(target)
    target.unlink()
    return target
