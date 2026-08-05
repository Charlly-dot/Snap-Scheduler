"""
utils/notifications.py

Thin wrapper around plyer.notification so the rest of the app doesn't
need to know/care about the notification backend, and failures (e.g. no
notification daemon on the host OS) never crash the app.
"""

from __future__ import annotations

from utils.logger import get_logger

logger = get_logger("notifications")

try:
    from plyer import notification as _plyer_notification
except Exception:  # pragma: no cover - plyer may not have a backend on some systems
    _plyer_notification = None


class Notifier:
    """Sends desktop notifications, respecting the user's on/off setting."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def notify(self, title: str, message: str) -> None:
        if not self.enabled:
            return
        if _plyer_notification is None:
            logger.debug("Notification backend unavailable: %s - %s", title, message)
            return
        try:
            _plyer_notification.notify(title=title, message=message, app_name="Snap Scheduler", timeout=6)
        except Exception as exc:
            logger.warning("Failed to send notification: %s", exc)

    # Convenience wrappers for common events -------------------------------
    def message_sent(self, recipient: str) -> None:
        self.notify("Message Sent", f"Your scheduled message to {recipient} was sent successfully.")

    def message_failed(self, recipient: str, reason: str) -> None:
        self.notify("Message Failed", f"Could not send message to {recipient}: {reason}")

    def scheduler_started(self) -> None:
        self.notify("Scheduler Started", "Snap Scheduler is now watching for pending messages.")

    def scheduler_stopped(self) -> None:
        self.notify("Scheduler Stopped", "Snap Scheduler has stopped processing messages.")
