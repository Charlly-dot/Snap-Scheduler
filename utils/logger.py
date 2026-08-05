"""
utils/logger.py

Configures rotating file + console logging, and mirrors log records into
the SQLite `logs` table so the Logs page can search/export them without
re-parsing the log file.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from typing import Optional

from config.settings import LOG_FILE
from database.models import LogEntry

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-18s | %(message)s"


class DatabaseLogHandler(logging.Handler):
    """Forwards log records into the database so the UI can display them."""

    def __init__(self, db_manager) -> None:
        super().__init__()
        self._db = db_manager

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._db.add_log(
                LogEntry(level=record.levelname, source=record.name, message=record.getMessage())
            )
        except Exception:
            # Never let logging itself crash the app.
            pass


def setup_logging(db_manager: Optional[object] = None) -> logging.Logger:
    """Configure the root 'snap_scheduler' logger. Safe to call once at startup."""
    logger = logging.getLogger("snap_scheduler")
    logger.setLevel(logging.DEBUG)

    if logger.handlers:  # already configured
        return logger

    formatter = logging.Formatter(_LOG_FORMAT)

    file_handler = RotatingFileHandler(LOG_FILE, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    if db_manager is not None:
        db_handler = DatabaseLogHandler(db_manager)
        db_handler.setFormatter(formatter)
        db_handler.setLevel(logging.INFO)
        logger.addHandler(db_handler)

    return logger


def get_logger(component: str) -> logging.Logger:
    """Return a child logger, e.g. get_logger('scheduler')."""
    return logging.getLogger(f"snap_scheduler.{component}")
