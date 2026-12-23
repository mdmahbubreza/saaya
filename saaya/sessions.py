"""Explicit local storage of validated aggregate snapshots. No coordinates or raw device data."""

import json
import os
import sqlite3
import uuid
from contextlib import closing, contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path

from .analysis import summarize
from .companion import MAX_REPORT_BYTES, parse_document
from .feasibility import validate_feasibility
from .journey import context
from .walk import LIMITATION, validate_summary

MAX_SESSIONS = 100
MAX_SNAPSHOTS = 50
RETENTION_DAYS = 30


class SessionError(ValueError):
    """Recoverable session-management error."""


def default_db():
    base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
    return base / "saaya" / "sessions.sqlite3"


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SessionStore:
    def __init__(self, path):
        self.path = Path(path).expanduser()

    @contextmanager
    def _connect(self, *, readonly=False):
        if self.path.is_symlink() or (self.path.exists() and not self.path.is_file()):
            raise SessionError("Select a regular SQLite database file")
        if readonly:
            if not self.path.is_file():
                raise SessionError("Session database not found")
            uri = self.path.resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True, timeout=5)) as con:
                con.row_factory = sqlite3.Row
                con.execute("PRAGMA query_only = ON")
                con.execute("BEGIN")
                yield con
            return
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with closing(sqlite3.connect(self.path, timeout=5)) as con:
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys = ON")
            con.execute("PRAGMA secure_delete = ON")
            con.execute("PRAGMA journal_mode = DELETE")
            try:
                con.execute("BEGIN IMMEDIATE")
                con.execute("""CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, closed_at TEXT)""")
                con.execute("""CREATE TABLE IF NOT EXISTS snapshots (
                    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                    seq INTEGER NOT NULL, imported_at TEXT NOT NULL,
                    payload TEXT NOT NULL, PRIMARY KEY (session_id, seq))""")
                con.execute("""CREATE TABLE IF NOT EXISTS journey_context (
                    session_id TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
                    mode TEXT NOT NULL, duration_minutes INTEGER, distance_m INTEGER)""")
                con.execute("""CREATE TABLE IF NOT EXISTS walk_summaries (
                    session_id TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
                    payload TEXT NOT NULL)""")
                yield con
                con.commit()
            except BaseException:
                con.rollback()
                raise

    @staticmethod
    def _get(con, session_id):
        row = con.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if row is None:
            raise SessionError("Session not found")
        return dict(row)

    def start(self, *, walk=None):
        payload = json.dumps(validate_summary(walk)) if walk is not None else None
        with self._connect() as con:
            if con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] >= MAX_SESSIONS:
                raise SessionError("Session limit reached; delete unneeded sessions first")
            session_id = uuid.uuid4().hex
            now = _now()
            con.execute("INSERT INTO sessions VALUES (?, ?, ?)", (session_id, now, now if payload else None))
            if payload:
                con.execute("INSERT INTO walk_summaries VALUES (?, ?)", (session_id, payload))
        return session_id

    def add(self, session_id, report):
        validated = validate_feasibility(report)
        payload = json.dumps(validated, separators=(",", ":"), sort_keys=True)
        with self._connect() as con:
            row = self._get(con, session_id)
            if row["closed_at"] is not None:
                raise SessionError("Session is closed")
            count = con.execute("SELECT COUNT(*) FROM snapshots WHERE session_id = ?", (session_id,)).fetchone()[0]
            if count >= MAX_SNAPSHOTS:
                raise SessionError("Snapshot limit reached")
            con.execute("INSERT INTO snapshots VALUES (?, ?, ?, ?)",
                        (session_id, count + 1, _now(), payload))
        return count + 1

    def finish(self, session_id):
        with self._connect() as con:
            row = self._get(con, session_id)
            if row["closed_at"] is None:
                con.execute("UPDATE sessions SET closed_at = ? WHERE id = ?", (_now(), session_id))

    @staticmethod
    def _has_snapshots(con):
        return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='snapshots'").fetchone() is not None

    def history(self):
        if not self.path.exists():
            return []
        with self._connect(readonly=True) as con:
            if not self._has_snapshots(con):
                return [dict(row) for row in con.execute(
                    "SELECT id, created_at, closed_at, 0 AS snapshot_count FROM sessions ORDER BY created_at DESC, id DESC")]
            return [dict(row) for row in con.execute("""
                SELECT s.id, s.created_at, s.closed_at, COUNT(p.seq) AS snapshot_count
                FROM sessions s LEFT JOIN snapshots p ON p.session_id = s.id
                GROUP BY s.id ORDER BY s.created_at DESC, s.id DESC
                """)]

    def report(self, session_id):
        with self._connect(readonly=True) as con:
            session = self._get(con, session_id)
            rows = []
            if self._has_snapshots(con):
                rows = con.execute(
                    "SELECT substr(CAST(payload AS BLOB), 1, ?) AS payload FROM snapshots "
                    "WHERE session_id = ? ORDER BY seq LIMIT ?",
                    (MAX_REPORT_BYTES + 1, session_id, MAX_SNAPSHOTS + 1)).fetchall()
            if len(rows) > MAX_SNAPSHOTS:
                raise SessionError("Invalid snapshot count")
            reports = [parse_document(row["payload"]) for row in rows]
            journey = self._journey(con, session_id)
            result = {"session": session, "analysis": summarize(reports), "journey": journey}
            if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='walk_summaries'").fetchone():
                row = con.execute("SELECT substr(CAST(payload AS BLOB), 1, ?) FROM walk_summaries "
                                  "WHERE session_id = ?", (MAX_REPORT_BYTES + 1, session_id)).fetchone()
                if row:
                    result["walk"] = validate_summary(parse_document(row[0]))
                    result["walk_limitation"] = LIMITATION
                    result["analysis"]["notices"] = []
            return result

    @staticmethod
    def _journey(con, session_id):
        if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='journey_context'").fetchone():
            return None
        row = con.execute("SELECT mode, duration_minutes, distance_m FROM journey_context WHERE session_id = ?", (session_id,)).fetchone()
        return context(**dict(row)) if row is not None else None

    def journey(self, session_id):
        with self._connect(readonly=True) as con:
            self._get(con, session_id)
            return self._journey(con, session_id)

    def set_journey(self, session_id, mode, duration_minutes=None, distance_m=None):
        value = context(mode, duration_minutes, distance_m)
        with self._connect() as con:
            self._get(con, session_id)
            con.execute("""INSERT INTO journey_context VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET mode=excluded.mode,
                duration_minutes=excluded.duration_minutes, distance_m=excluded.distance_m""",
                (session_id, value["mode"], value["duration_minutes"], value["distance_m"]))
        return value

    def clear_journey(self, session_id):
        with self._connect() as con:
            self._get(con, session_id)
            con.execute("DELETE FROM journey_context WHERE session_id = ?", (session_id,))

    def delete(self, session_id):
        with self._connect() as con:
            self._get(con, session_id)
            con.execute("DELETE FROM sessions WHERE id = ?", (session_id,))

    def purge_expired(self):
        cutoff = (datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)).isoformat(timespec="seconds")
        with self._connect() as con:
            cursor = con.execute("DELETE FROM sessions WHERE closed_at IS NOT NULL AND closed_at <= ?", (cutoff,))
            return cursor.rowcount
