"""Read Android's cache for a user-approved check. No active scanning or raw logging."""
import hashlib
import json
import os
import re
import secrets
import selectors
import signal
import shutil
import subprocess
import time

from .companion import _unique_fields

LIMIT = 512 * 1024
TIMEOUT = 10
ADDRESS = re.compile(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}")
FRESH_SECONDS = 60


class Unavailable(Exception):
    """Only fixed user-facing messages may cross the helper boundary."""


class NoResults(Unavailable):
    """Temporary lack of fresh observations, eligible for a later scheduled read."""


def boot_time():
    try:
        return time.clock_gettime_ns(time.CLOCK_BOOTTIME) // 1000
    except (AttributeError, OSError, ValueError):
        raise Unavailable("Cannot verify Wi-Fi freshness on this system.") from None


def _read_cache():
    command = shutil.which("termux-wifi-scaninfo")
    if not command:
        raise Unavailable("Wi-Fi needs termux-wifi-scaninfo and a compatible Termux:API service. Manual check-ins work without them.")
    end = time.monotonic() + TIMEOUT
    data = bytearray()
    with subprocess.Popen([command], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, start_new_session=True) as proc:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                while True:
                    remaining = end - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise Unavailable("Wi-Fi helper timed out.")
                    chunk = os.read(proc.stdout.fileno(), 16384)
                    if not chunk:
                        break
                    data.extend(chunk)
                    if len(data) > LIMIT:
                        raise Unavailable("Wi-Fi response too large.")
            if proc.wait(timeout=max(0, end - time.monotonic())):
                raise Unavailable("Wi-Fi helper failed. Check Android permissions and settings.")
        finally:
            if proc.returncode is None:
                # The command is a shell wrapper. Stop the child helper too.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    return data


def fresh_tokens(raw, now_us, key):
    """Drop names, invalid addresses, placeholders, duplicates and stale data."""
    try:
        rows = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError):
        raise Unavailable("Unusable Wi-Fi response.") from None
    if isinstance(rows, dict) and ("API_ERROR" in rows or "error" in rows):
        raise Unavailable("Android could not supply results. Check Wi-Fi, location settings and permissions.")
    if not isinstance(rows, list) or len(rows) > 2048:
        raise Unavailable("Unsupported Wi-Fi response.")
    if not rows:
        raise NoResults("Empty Wi-Fi cache. Coverage unknown.")
    tokens = set()
    for row in rows:
        if not isinstance(row, dict):
            raise Unavailable("Malformed Wi-Fi result.")
        stamp = row.get("timestamp")
        address = row.get("bssid")
        if type(stamp) is not int or stamp <= 0 or not 0 <= now_us - stamp <= FRESH_SECONDS * 1_000_000:
            continue
        if not isinstance(address, str):
            continue
        address = address.lower()
        if (not ADDRESS.fullmatch(address) or int(address[:2], 16) & 1 or
                address in ("00:00:00:00:00:00", "02:00:00:00:00:00")):
            continue
        tokens.add(hashlib.blake2s(address.encode("ascii"), key=key, digest_size=16).digest())
    if not tokens:
        raise NoResults("No usable Wi-Fi results from the last 60 seconds.")
    return frozenset(tokens)


def sample(key):
    try:
        raw = _read_cache()
        now = boot_time()
        return now // 1_000_000, fresh_tokens(raw, now, key)
    except subprocess.TimeoutExpired:
        raise Unavailable("Wi-Fi helper timed out.") from None
    except (OSError, subprocess.SubprocessError):
        raise Unavailable("Wi-Fi helper unavailable. Manual check-ins still work.") from None


def readiness():
    """One opt-in check, isolated from all walks and persistent storage."""
    try:
        _, tokens = sample(secrets.token_bytes(32))
    except Unavailable as exc:
        return {"status": "unavailable", "detail": str(exc)}
    if len(tokens) < 3:
        return {"status": "sparse", "detail": "Fewer than three usable recent Wi-Fi access points."}
    return {"status": "ready", "detail": "One usable cache read. Future coverage may change."}
