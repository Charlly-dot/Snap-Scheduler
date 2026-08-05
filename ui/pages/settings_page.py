"""
ui/pages/settings_page.py

Theme, browser, notification, and backup/export settings.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from tkinter import filedialog

import customtkinter as ctk

from config.settings import COLORS, DB_PATH


class SettingsPage(ctk.CTkFrame):
    def __init__(self, master, app_context, **kwargs) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.ctx = app_context
        settings = self.ctx.db.load_settings()

        ctk.CTkLabel(self, text="Settings", font=ctk.CTkFont(size=24, weight="bold")).pack(
            anchor="w", padx=30, pady=(24, 10))

        card = ctk.CTkFrame(self, corner_radius=14, fg_color=COLORS["bg_card"])
        card.pack(fill="both", expand=True, padx=30, pady=10)

        self.theme_var = ctk.StringVar(value=settings.theme)
        self._row(card, "Theme", ctk.CTkOptionMenu(
            card, values=["Dark", "Light", "System"], variable=self.theme_var,
            command=self._apply_theme))

        self.headless_var = ctk.BooleanVar(value=settings.headless_browser)
        self._row(card, "Run browser headless", ctk.CTkSwitch(card, text="", variable=self.headless_var))

        self.notify_var = ctk.BooleanVar(value=settings.notifications_enabled)
        self._row(card, "Enable notifications", ctk.CTkSwitch(card, text="", variable=self.notify_var))

        self.autostart_var = ctk.BooleanVar(value=settings.auto_start_scheduler)
        self._row(card, "Auto-start scheduler on launch", ctk.CTkSwitch(card, text="", variable=self.autostart_var))

        self.retry_var = ctk.StringVar(value=str(settings.retry_attempts))
        self._row(card, "Retry attempts on failure", ctk.CTkEntry(card, textvariable=self.retry_var, width=60))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=20)
        ctk.CTkButton(btn_row, text="Save Settings", fg_color=COLORS["accent"],
                      text_color=COLORS["bg_primary"], command=self._save).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Backup Database", command=self._backup_db).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Export Settings", command=self._export_settings).pack(side="left", padx=6)

    def _row(self, master, label: str, widget) -> None:
        row = ctk.CTkFrame(master, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(row, text=label, width=260, anchor="w").pack(side="left")
        widget.pack(side="left")

    def _apply_theme(self, value: str) -> None:
        ctk.set_appearance_mode(value)

    def _save(self) -> None:
        settings = self.ctx.db.load_settings()
        settings.theme = self.theme_var.get()
        settings.headless_browser = self.headless_var.get()
        settings.notifications_enabled = self.notify_var.get()
        settings.auto_start_scheduler = self.autostart_var.get()
        try:
            settings.retry_attempts = int(self.retry_var.get())
        except ValueError:
            settings.retry_attempts = 3
        self.ctx.db.save_settings(settings)
        self.ctx.notifier.enabled = settings.notifications_enabled
        self.ctx.show_info("Settings", "Settings saved successfully.")

    def _backup_db(self) -> None:
        dest = filedialog.asksaveasfilename(
            defaultextension=".db",
            initialfile=f"snap_scheduler_backup_{datetime.now():%Y%m%d_%H%M%S}.db",
        )
        if dest:
            shutil.copy(DB_PATH, dest)
            self.ctx.show_info("Backup Complete", f"Database backed up to {dest}")

    def _export_settings(self) -> None:
        dest = filedialog.asksaveasfilename(defaultextension=".json", initialfile="settings_export.json")
        if dest:
            settings = self.ctx.db.load_settings()
            with open(dest, "w", encoding="utf-8") as f:
                json.dump(settings.__dict__, f, indent=2)
            self.ctx.show_info("Export Complete", f"Settings exported to {dest}")
