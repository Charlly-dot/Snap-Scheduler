"""
utils/export_import.py

Export the current schedule to JSON, or import one back in. Used by the
Settings/Scheduled Messages pages and reachable from the CLI for backups.
"""

from __future__ import annotations

import json
from pathlib import Path

from database.db_manager import DatabaseManager
from database.models import ScheduledMessage


def export_schedule(db: DatabaseManager, path: str | Path) -> int:
    messages = db.get_all_messages()
    payload = [
        {
            "recipient": m.recipient, "message": m.message, "send_date": m.send_date,
            "send_time": m.send_time, "delay_seconds": m.delay_seconds,
            "recurrence": m.recurrence, "status": m.status,
        }
        for m in messages
    ]
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return len(payload)


def import_schedule(db: DatabaseManager, path: str | Path) -> int:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    count = 0
    for item in data:
        msg = ScheduledMessage(
            recipient=item["recipient"], message=item["message"], send_date=item["send_date"],
            send_time=item["send_time"], delay_seconds=item.get("delay_seconds", 0),
            recurrence=item.get("recurrence", "none"),
        )
        db.add_message(msg)
        count += 1
    return count
