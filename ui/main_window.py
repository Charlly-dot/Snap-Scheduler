"""
ui/main_window.py

Root window: builds the sidebar + page container, and exposes an
`AppContext` that every page uses to reach the database, scheduler,
notifier, and shared dialog helpers — so pages never reach into each
other directly.
"""

from __future__ import annotations

from tkinter import messagebox
from typing import Optional

import customtkinter as ctk

from config.settings import APP_NAME, WINDOW_SIZE, MIN_WINDOW_SIZE, COLORS
from database.db_manager import DatabaseManager
from database.models import ScheduledMessage
from scheduler.job_scheduler import SchedulerService
from utils.notifications import Notifier
from utils.logger import setup_logging, get_logger

from ui.components.sidebar import Sidebar, NAV_ITEMS
from ui.components.edit_dialog import EditMessageDialog
from ui.pages.dashboard import DashboardPage
from ui.pages.compose import ComposePage
from ui.pages.scheduled_messages import ScheduledMessagesPage
from ui.pages.settings_page import SettingsPage
from ui.pages.logs_page import LogsPage

logger = get_logger("ui")


class AppContext:
    """Shared services/handles passed down to every page."""

    def __init__(self, root: "MainWindow") -> None:
        self.root = root
        self.db = DatabaseManager()
        settings = self.db.load_settings()

        self.notifier = Notifier(enabled=settings.notifications_enabled)
        self.scheduler = SchedulerService(
            db=self.db, notifier=self.notifier, on_status_change=self.root.on_scheduler_status_change,
            headless=settings.headless_browser, retry_attempts=settings.retry_attempts,
            retry_delay_seconds=settings.retry_delay_seconds,
        )
        self.auto_start = settings.auto_start_scheduler

    # -- shared dialog helpers, so pages don't import tkinter.messagebox directly --
    def show_info(self, title: str, message: str) -> None:
        messagebox.showinfo(title, message)

    def show_error(self, title: str, message: str) -> None:
        messagebox.showerror(title, message)

    def confirm(self, title: str, message: str) -> bool:
        return messagebox.askyesno(title, message)

    def open_edit_dialog(self, message: ScheduledMessage, on_saved) -> None:
        EditMessageDialog(self.root, self, message, on_saved)

    def refresh_all(self) -> None:
        self.root.refresh_all_pages()


class MainWindow(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        setup_logging()  # file/console logging before DB-backed handler is attached

        self.title(APP_NAME)
        self.geometry(WINDOW_SIZE)
        self.minsize(*MIN_WINDOW_SIZE)
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")
        self.configure(fg_color=COLORS["bg_primary"])

        self.ctx = AppContext(self)
        setup_logging(self.ctx.db)  # now also mirror logs into the DB

        self.sidebar = Sidebar(self, on_navigate=self._show_page)
        self.sidebar.pack(side="left", fill="y")

        self.page_container = ctk.CTkFrame(self, fg_color=COLORS["bg_primary"])
        self.page_container.pack(side="left", fill="both", expand=True)

        self.pages: dict[str, ctk.CTkFrame] = {
            "Dashboard": DashboardPage(self.page_container, self.ctx),
            "Compose": ComposePage(self.page_container, self.ctx),
            "Scheduled Messages": ScheduledMessagesPage(self.page_container, self.ctx),
            "Logs": LogsPage(self.page_container, self.ctx),
            "Settings": SettingsPage(self.page_container, self.ctx),
        }
        for page in self.pages.values():
            page.place(relx=0, rely=0, relwidth=1, relheight=1)

        self._active_page = NAV_ITEMS[0]
        self._show_page(NAV_ITEMS[0])

        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        if self.ctx.auto_start:
            self.after(500, lambda: self.pages["Dashboard"]._start())  # noqa: SLF001

    # ------------------------------------------------------------------ #
    def _show_page(self, name: str) -> None:
        self._active_page = name
        self.pages[name].tkraise()
        refresh = getattr(self.pages[name], "refresh", None)
        if callable(refresh):
            refresh()

    def refresh_all_pages(self) -> None:
        for page in self.pages.values():
            refresh = getattr(page, "refresh", None)
            if callable(refresh):
                refresh()

    def on_scheduler_status_change(self, status: str) -> None:
        # Called from a background thread by SchedulerService; marshal to the UI thread.
        self.after(0, lambda: self.pages["Dashboard"].set_status(status))
        self.after(0, self.refresh_all_pages)

    # ------------------------------------------------------------------ #
    def _bind_shortcuts(self) -> None:
        self.bind("<Control-n>", lambda _e: self._show_page("Compose"))
        self.bind("<Control-s>", lambda _e: self._quick_save())
        self.bind("<Control-f>", lambda _e: self._show_page("Scheduled Messages"))
        self.bind("<Control-q>", lambda _e: self._on_close())

    def _quick_save(self) -> None:
        if self._active_page == "Compose":
            self.pages["Compose"]._schedule()  # noqa: SLF001

    def _on_close(self) -> None:
        try:
            if self.ctx.scheduler.state != "stopped":
                self.ctx.scheduler.stop()
        except Exception as exc:
            logger.error("Error while shutting down scheduler: %s", exc)
        finally:
            self.destroy()
