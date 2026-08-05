"""
utils/tray.py

Optional system tray icon so Snap Scheduler can keep running in the
background. Uses `pystray` if it's installed; degrades to a no-op
otherwise so this stays an optional extra rather than a hard dependency.
"""

from __future__ import annotations

from typing import Callable, Optional

from utils.logger import get_logger

logger = get_logger("tray")

try:
    import pystray
    from PIL import Image, ImageDraw
    _TRAY_AVAILABLE = True
except Exception:
    _TRAY_AVAILABLE = False


class TrayIcon:
    """Minimal tray icon with Show/Quit actions. No-op if pystray isn't installed."""

    def __init__(self, on_show: Callable[[], None], on_quit: Callable[[], None]) -> None:
        self.on_show = on_show
        self.on_quit = on_quit
        self._icon: Optional["pystray.Icon"] = None

    def available(self) -> bool:
        return _TRAY_AVAILABLE

    def _build_image(self):
        img = Image.new("RGB", (64, 64), "#0f0f14")
        draw = ImageDraw.Draw(img)
        draw.ellipse((8, 8, 56, 56), fill="#fffc00")
        return img

    def run_detached(self) -> None:
        if not _TRAY_AVAILABLE:
            logger.info("pystray not installed; system tray disabled.")
            return
        menu = pystray.Menu(
            pystray.MenuItem("Show Snap Scheduler", lambda: self.on_show()),
            pystray.MenuItem("Quit", lambda: self._quit()),
        )
        self._icon = pystray.Icon("snap_scheduler", self._build_image(), "Snap Scheduler", menu)
        self._icon.run_detached()

    def _quit(self) -> None:
        if self._icon:
            self._icon.stop()
        self.on_quit()

    def stop(self) -> None:
        if self._icon:
            self._icon.stop()
