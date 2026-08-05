"""
database/db_manager.py

Thread-safe SQLite access layer. All queries live here so the rest of the
app never writes raw SQL.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from typing import Iterator, Optional

from config.settings import DB_PATH, AppSettings
from database.models import ScheduledMessage, LogEntry


class DatabaseManager:
    """Owns the single SQLite connection and exposes typed CRUD helpers."""

    def __init__(self, db_path=DB_PATH) -> None:
        self._db_path = str(db_path)
        self._lock = threading.RLock()
        self._init_schema()

    # ------------------------------------------------------------------ #
    # Connection helpers
    # ------------------------------------------------------------------ #
    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    recipient       TEXT NOT NULL,
                    message         TEXT NOT NULL,
                    send_date       TEXT NOT NULL,
                    send_time       TEXT NOT NULL,
                    delay_seconds   INTEGER DEFAULT 0,
                    recurrence      TEXT DEFAULT 'none',
                    status          TEXT DEFAULT 'pending',
                    created_at      TEXT NOT NULL,
                    sent_at         TEXT,
                    error_message   TEXT,
                    job_id          TEXT
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key     TEXT PRIMARY KEY,
                    value   TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS logs (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    level       TEXT NOT NULL,
                    source      TEXT NOT NULL,
                    message     TEXT NOT NULL,
                    created_at  TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_messages_status ON messages(status);
                CREATE INDEX IF NOT EXISTS idx_messages_date ON messages(send_date, send_time);
                """
            )

    # ------------------------------------------------------------------ #
    # Messages
    # ------------------------------------------------------------------ #
    def add_message(self, msg: ScheduledMessage) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """INSERT INTO messages
                   (recipient, message, send_date, send_time, delay_seconds,
                    recurrence, status, created_at, sent_at, error_message, job_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (msg.recipient, msg.message, msg.send_date, msg.send_time,
                 msg.delay_seconds, msg.recurrence, msg.status, msg.created_at,
                 msg.sent_at, msg.error_message, msg.job_id),
            )
            return cur.lastrowid

    def update_message(self, msg: ScheduledMessage) -> None:
        if msg.id is None:
            raise ValueError("Cannot update a message without an id")
        with self._lock, self._connect() as conn:
            conn.execute(
                """UPDATE messages SET recipient=?, message=?, send_date=?, send_time=?,
                   delay_seconds=?, recurrence=?, status=?, sent_at=?, error_message=?, job_id=?
                   WHERE id=?""",
                (msg.recipient, msg.message, msg.send_date, msg.send_time,
                 msg.delay_seconds, msg.recurrence, msg.status, msg.sent_at,
                 msg.error_message, msg.job_id, msg.id),
            )

    def delete_message(self, message_id: int) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE id = ?", (message_id,))

    def get_message(self, message_id: int) -> Optional[ScheduledMessage]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
            return self._row_to_message(row) if row else None

    def get_all_messages(self) -> list[ScheduledMessage]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM messages ORDER BY send_date, send_time").fetchall()
            return [self._row_to_message(r) for r in rows]

    def get_pending_messages(self) -> list[ScheduledMessage]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE status = 'pending' ORDER BY send_date, send_time"
            ).fetchall()
            return [self._row_to_message(r) for r in rows]

    def counts_by_status(self) -> dict[str, int]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT status, COUNT(*) AS c FROM messages GROUP BY status").fetchall()
            return {r["status"]: r["c"] for r in rows}

    @staticmethod
    def _row_to_message(row: sqlite3.Row) -> ScheduledMessage:
        return ScheduledMessage(
            id=row["id"], recipient=row["recipient"], message=row["message"],
            send_date=row["send_date"], send_time=row["send_time"],
            delay_seconds=row["delay_seconds"], recurrence=row["recurrence"],
            status=row["status"], created_at=row["created_at"], sent_at=row["sent_at"],
            error_message=row["error_message"], job_id=row["job_id"],
        )

    # ------------------------------------------------------------------ #
    # Settings
    # ------------------------------------------------------------------ #
    def load_settings(self) -> AppSettings:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        data = {r["key"]: json.loads(r["value"]) for r in rows}
        return AppSettings(**{**AppSettings().__dict__, **data})

    def save_settings(self, settings: AppSettings) -> None:
        with self._lock, self._connect() as conn:
            for key, value in settings.__dict__.items():
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, json.dumps(value)),
                )

    # ------------------------------------------------------------------ #
    # Logs
    # ------------------------------------------------------------------ #
    def add_log(self, entry: LogEntry) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO logs (level, source, message, created_at) VALUES (?, ?, ?, ?)",
                (entry.level, entry.source, entry.message, entry.created_at),
            )

    def get_logs(self, search: str = "", limit: int = 500) -> list[LogEntry]:
        with self._lock, self._connect() as conn:
            if search:
                rows = conn.execute(
                    "SELECT * FROM logs WHERE message LIKE ? ORDER BY id DESC LIMIT ?",
                    (f"%{search}%", limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
        return [
            LogEntry(id=r["id"], level=r["level"], source=r["source"],
                     message=r["message"], created_at=r["created_at"])
            for r in rows
        ]

    def clear_logs(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM logs")
