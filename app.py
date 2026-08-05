"""
app.py

Snap Scheduler entry point. Run with:  python app.py
"""

from __future__ import annotations

import sys
import traceback
from tkinter import messagebox

from utils.logger import setup_logging, get_logger


def main() -> None:
    setup_logging()
    logger = get_logger("app")
    logger.info("Starting Snap Scheduler...")

    try:
        from ui.main_window import MainWindow
        window = MainWindow()
        window.mainloop()
    except Exception:
        logger.exception("Fatal error during startup")
        traceback.print_exc()
        try:
            messagebox.showerror("Snap Scheduler - Fatal Error",
                                  "The application encountered a fatal error and must close.\n"
                                  "See logs/snap_scheduler.log for details.")
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
