"""
utils/updater.py

Placeholder for a future auto-update mechanism. Intentionally minimal:
the real implementation would check a release manifest URL, compare
semantic versions, and download/apply an update package. Wiring it up
is left for a future iteration since it depends on a chosen release host.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from config.settings import APP_VERSION
from utils.logger import get_logger

logger = get_logger("updater")


@dataclass
class UpdateInfo:
    version: str
    download_url: str
    notes: str = ""


class UpdateChecker:
    """Stub updater. `check_for_update` always returns None until a real
    manifest endpoint is wired in."""

    def __init__(self, manifest_url: Optional[str] = None) -> None:
        self.manifest_url = manifest_url
        self.current_version = APP_VERSION

    def check_for_update(self) -> Optional[UpdateInfo]:
        if not self.manifest_url:
            logger.debug("No update manifest configured; skipping update check.")
            return None
        # Future: fetch self.manifest_url, parse version, compare to current_version.
        logger.debug("Update checking is not yet implemented.")
        return None
