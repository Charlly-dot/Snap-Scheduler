"""
database/models.py

Dataclasses representing the core domain objects. Keeping these separate
from the DB layer means the rest of the app never has to deal with raw
sqlite3.Row objects.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from config.settings import STATUS_PENDING, RECURRENCE_NONE


@dataclass
class ScheduledMessage:
    """A single scheduled Snapchat message."""

    recipient: str
    message: str
    send_date: str              # ISO date  "YYYY-MM-DD"
    send_time: str              # 24h time  "HH:MM"
    delay_seconds: int = 0
    recurrence: str = RECURRENCE_NONE
    status: str = STATUS_PENDING
    id: Optional[int] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    sent_at: Optional[str] = None
    error_message: Optional[str] = None
    job_id: Optional[str] = None  # APScheduler job id, for cancel/reschedule

    @property
    def scheduled_datetime(self) -> datetime:
        return datetime.strptime(f"{self.send_date} {self.send_time}", "%Y-%m-%d %H:%M")

    @property
    def preview(self) -> str:
        text = self.message.strip().replace("\n", " ")
        return text if len(text) <= 40 else text[:37] + "..."


@dataclass
class LogEntry:
    """A single log record persisted alongside the rotating log file."""

    level: str
    source: str
    message: str
    id: Optional[int] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
