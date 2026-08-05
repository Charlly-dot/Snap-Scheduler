"""
utils/validators.py

Small, pure validation helpers used by the Compose page (and anywhere
else user input needs checking) so validation logic isn't duplicated
across UI widgets.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

MAX_MESSAGE_LENGTH = 2000


def validate_message_form(
    recipient: str,
    message: str,
    send_date: str,
    send_time: str,
) -> Optional[str]:
    """Return an error string if invalid, otherwise None."""
    if not recipient or not recipient.strip():
        return "Recipient name cannot be empty."
    if not message or not message.strip():
        return "Message cannot be empty."
    if len(message) > MAX_MESSAGE_LENGTH:
        return f"Message exceeds {MAX_MESSAGE_LENGTH} characters."
    if not send_date or not send_time:
        return "Please choose both a date and a time."

    try:
        scheduled = datetime.strptime(f"{send_date} {send_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        return "Date or time format is invalid."

    if scheduled < datetime.now():
        return "Scheduled date/time cannot be in the past."

    return None


def validate_time_string(value: str) -> bool:
    try:
        datetime.strptime(value, "%H:%M")
        return True
    except ValueError:
        return False
