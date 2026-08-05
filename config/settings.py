"""
config/settings.py

Central configuration for Snap Scheduler.
Holds paths, defaults, and app-wide constants so nothing is hardcoded
throughout the codebase.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------- #
# Base paths
# --------------------------------------------------------------------------- #
BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
LOGS_DIR = BASE_DIR / "logs"
DATABASE_DIR = BASE_DIR / "database"
DB_PATH = DATABASE_DIR / "snap_scheduler.db"
LOG_FILE = LOGS_DIR / "snap_scheduler.log"
BROWSER_PROFILE_DIR = BASE_DIR / ".browser_profile"

for _dir in (ASSETS_DIR, LOGS_DIR, DATABASE_DIR, BROWSER_PROFILE_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------------------------------- #
# App metadata
# --------------------------------------------------------------------------- #
APP_NAME = "Snap Scheduler"
APP_VERSION = "1.0.0"
WINDOW_SIZE = "1100x700"
MIN_WINDOW_SIZE = (1000, 650)

SNAPCHAT_WEB_URL = "https://web.snapchat.com"

# --------------------------------------------------------------------------- #
# Theme
# --------------------------------------------------------------------------- #
COLORS = {
    "bg_primary": "#0f0f14",
    "bg_secondary": "#17171f",
    "bg_card": "#1e1e2a",
    "accent": "#fffc00",       # Snapchat yellow accent, used sparingly
    "accent_hover": "#e6e300",
    "text_primary": "#f5f5f7",
    "text_secondary": "#9a9aa5",
    "success": "#2ecc71",
    "warning": "#f39c12",
    "danger": "#e74c3c",
    "border": "#2a2a38",
}

FONT_FAMILY = "Segoe UI"

# --------------------------------------------------------------------------- #
# Message status enum values (kept as plain strings to stay SQLite-friendly)
# --------------------------------------------------------------------------- #
STATUS_PENDING = "pending"
STATUS_SENT = "sent"
STATUS_FAILED = "failed"
STATUS_RUNNING = "running"
STATUS_CANCELLED = "cancelled"

ALL_STATUSES = (STATUS_PENDING, STATUS_RUNNING, STATUS_SENT, STATUS_FAILED, STATUS_CANCELLED)

RECURRENCE_NONE = "none"
RECURRENCE_DAILY = "daily"
RECURRENCE_WEEKLY = "weekly"
RECURRENCE_MONTHLY = "monthly"


@dataclass
class AppSettings:
    """User-configurable application settings, mirrored in the `settings` DB table."""

    theme: str = "Dark"                     # Dark | Light | System
    headless_browser: bool = False
    notifications_enabled: bool = True
    auto_start_scheduler: bool = False
    retry_attempts: int = 3
    retry_delay_seconds: int = 5
    check_interval_seconds: int = 15
    extra: dict = field(default_factory=dict)
