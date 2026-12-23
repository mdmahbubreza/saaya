"""Explicit local storage of validated aggregate snapshots. No location or raw device data."""

import json
import os
import sqlite3
import uuid
from contextlib import closing, contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path

from .analysis import summarize
from .feasibility import validate_feasibility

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
    def _connect(self):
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

    def start(self):
        with self._connect() as con:
            if con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] >= MAX_SESSIONS:
                raise SessionError("Session limit reached; delete unneeded sessions first")
            session_id = uuid.uuid4().hex
            con.execute("INSERT INTO sessions VALUES (?, ?, NULL)", (session_id, _now()))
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

    def history(self):
        if not self.path.exists():
            return []
        with self._connect() as con:
            return [dict(row) for row in con.execute("""
                SELECT s.id, s.created_at, s.closed_at, COUNT(p.seq) AS snapshot_count
                FROM sessions s LEFT JOIN snapshots p ON p.session_id = s.id
                GROUP BY s.id ORDER BY s.created_at DESC, s.id DESC
                """)]

    def report(self, session_id):
        with self._connect() as con:
            session = self._get(con, session_id)
            rows = con.execute("SELECT payload FROM snapshots WHERE session_id = ? ORDER BY seq",
                               (session_id,)).fetchall()
            reports = [validate_feasibility(json.loads(row["payload"])) for row in rows]
            return {"session": session, "analysis": summarize(reports)}

    def delete(self, session_id):
        with self._connect() as con:
            self._get(con, session_id)
            con.execute("DELETE FROM sessions WHERE id = ?", (session_id,))

    def purge_expired(self):
        cutoff = (datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)).isoformat(timespec="seconds")
        with self._connect() as con:
            cursor = con.execute("DELETE FROM sessions WHERE closed_at IS NOT NULL AND closed_at <= ?", (cutoff,))
            return cursor.rowcount
