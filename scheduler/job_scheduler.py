"""
scheduler/job_scheduler.py

Wraps APScheduler's BackgroundScheduler to schedule, persist, and recover
message-send jobs. Runs on its own thread pool so the UI never blocks.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from typing import Callable, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor

from config.settings import (
    DATABASE_DIR, STATUS_PENDING, STATUS_RUNNING, STATUS_SENT, STATUS_FAILED,
    RECURRENCE_DAILY, RECURRENCE_WEEKLY, RECURRENCE_MONTHLY,
)
from database.db_manager import DatabaseManager
from database.models import ScheduledMessage
from automation.snapchat_bot import SnapchatBot
from utils.logger import get_logger
from utils.notifications import Notifier

logger = get_logger("scheduler")

JOBSTORE_URL = f"sqlite:///{DATABASE_DIR / 'jobs.sqlite'}"


class SchedulerService:
    """
    Owns the APScheduler instance and coordinates:
      - loading pending messages from the DB on startup (recovery),
      - scheduling one-off / recurring jobs,
      - running Snapchat sends via SnapchatBot,
      - updating message status + notifying,
      - reporting live status back to the UI via a callback.
    """

    def __init__(self, db: DatabaseManager, notifier: Notifier,
                 on_status_change: Optional[Callable[[str], None]] = None,
                 headless: bool = False, retry_attempts: int = 3,
                 retry_delay_seconds: int = 5) -> None:
        self.db = db
        self.notifier = notifier
        self.on_status_change = on_status_change or (lambda status: None)
        self.headless = headless
        self.retry_attempts = retry_attempts
        self.retry_delay_seconds = retry_delay_seconds

        self._lock = threading.RLock()
        self._bot: Optional[SnapchatBot] = None
        self._state = "stopped"  # stopped | running | paused

        self._scheduler = BackgroundScheduler(
            jobstores={"default": SQLAlchemyJobStore(url=JOBSTORE_URL)},
            executors={"default": ThreadPoolExecutor(max_workers=4)},
            job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 3600},
        )

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #
    @property
    def state(self) -> str:
        return self._state

    def start(self) -> None:
        with self._lock:
            if self._state == "running":
                return
            logger.info("Starting scheduler service...")
            if not self._scheduler.running:
                self._scheduler.start()
            else:
                self._scheduler.resume()

            self._bot = SnapchatBot(
                headless=self.headless,
                retry_attempts=self.retry_attempts,
                retry_delay_seconds=self.retry_delay_seconds,
            )
            self._bot.start()
            self._bot.wait_for_login(timeout_seconds=120)

            self._recover_pending_jobs()

            self._state = "running"
            self.notifier.scheduler_started()
            self.on_status_change(self._state)
            logger.info("Scheduler service started.")

    def pause(self) -> None:
        with self._lock:
            if self._state != "running":
                return
            self._scheduler.pause()
            self._state = "paused"
            self.on_status_change(self._state)
            logger.info("Scheduler paused.")

    def resume(self) -> None:
        with self._lock:
            if self._state != "paused":
                return
            self._scheduler.resume()
            self._state = "running"
            self.on_status_change(self._state)
            logger.info("Scheduler resumed.")

    def stop(self) -> None:
        with self._lock:
            if self._state == "stopped":
                return
            logger.info("Stopping scheduler service...")
            self._scheduler.pause()
            if self._bot:
                self._bot.stop()
                self._bot = None
            self._state = "stopped"
            self.notifier.scheduler_stopped()
            self.on_status_change(self._state)
            logger.info("Scheduler service stopped.")

    # ------------------------------------------------------------------ #
    # Job management
    # ------------------------------------------------------------------ #
    def schedule_message(self, msg: ScheduledMessage) -> None:
        """Create (or recreate) an APScheduler job for a message."""
        run_date = msg.scheduled_datetime + timedelta(seconds=msg.delay_seconds)
        job = self._scheduler.add_job(
            self._execute_send,
            trigger=DateTrigger(run_date=run_date),
            args=[msg.id],
            id=f"msg-{msg.id}",
            replace_existing=True,
        )
        msg.job_id = job.id
        self.db.update_message(msg)
        logger.info("Scheduled message id=%s for %s", msg.id, run_date.isoformat())

    def cancel_message(self, msg: ScheduledMessage) -> None:
        if msg.job_id:
            try:
                self._scheduler.remove_job(msg.job_id)
            except Exception:
                pass

    def send_now(self, message_id: int) -> None:
        """Manually trigger an immediate send, bypassing the scheduled time."""
        self._scheduler.add_job(
            self._execute_send, args=[message_id], id=f"now-{message_id}-{datetime.now().timestamp()}",
        )

    def _recover_pending_jobs(self) -> None:
        """On startup, re-schedule any pending messages not already in the jobstore."""
        pending = self.db.get_pending_messages()
        existing_job_ids = {job.id for job in self._scheduler.get_jobs()}
        for msg in pending:
            if msg.job_id and msg.job_id in existing_job_ids:
                continue
            self.schedule_message(msg)
        logger.info("Recovered %d pending message(s).", len(pending))

    # ------------------------------------------------------------------ #
    # Execution
    # ------------------------------------------------------------------ #
    def _execute_send(self, message_id: int) -> None:
        msg = self.db.get_message(message_id)
        if msg is None:
            logger.warning("Message id=%s no longer exists; skipping.", message_id)
            return
        if msg.status in (STATUS_SENT, STATUS_RUNNING):
            return  # prevent duplicate execution

        msg.status = STATUS_RUNNING
        self.db.update_message(msg)

        if self._bot is None or not self._bot.is_running():
            logger.error("Automation bot is not running; cannot send message id=%s", message_id)
            self._mark_failed(msg, "Browser automation is not running.")
            return

        result = self._bot.send_message(msg.recipient, msg.message)

        if result.success:
            msg.status = STATUS_SENT
            msg.sent_at = datetime.now().isoformat(timespec="seconds")
            msg.error_message = None
            self.db.update_message(msg)
            self.notifier.message_sent(msg.recipient)
            logger.info("Message id=%s sent to %s.", msg.id, msg.recipient)
            self._schedule_next_recurrence(msg)
        else:
            self._mark_failed(msg, result.error or "Unknown failure")

    def _mark_failed(self, msg: ScheduledMessage, error: str) -> None:
        msg.status = STATUS_FAILED
        msg.error_message = error
        self.db.update_message(msg)
        self.notifier.message_failed(msg.recipient, error)
        logger.error("Message id=%s to %s failed: %s", msg.id, msg.recipient, error)

    def _schedule_next_recurrence(self, msg: ScheduledMessage) -> None:
        delta = {
            RECURRENCE_DAILY: timedelta(days=1),
            RECURRENCE_WEEKLY: timedelta(weeks=1),
            RECURRENCE_MONTHLY: timedelta(days=30),
        }.get(msg.recurrence)
        if delta is None:
            return
        next_dt = msg.scheduled_datetime + delta
        new_msg = ScheduledMessage(
            recipient=msg.recipient, message=msg.message,
            send_date=next_dt.strftime("%Y-%m-%d"), send_time=next_dt.strftime("%H:%M"),
            delay_seconds=msg.delay_seconds, recurrence=msg.recurrence,
        )
        new_msg.id = self.db.add_message(new_msg)
        self.schedule_message(new_msg)
        logger.info("Queued next recurrence of message id=%s -> new id=%s at %s",
                    msg.id, new_msg.id, next_dt.isoformat())
