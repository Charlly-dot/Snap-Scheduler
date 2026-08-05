"""
ui/components/edit_dialog.py

Modal dialog for editing an existing scheduled message.
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable

import customtkinter as ctk
from tkcalendar import DateEntry

from config.settings import COLORS
from database.models import ScheduledMessage
from utils.validators import validate_message_form


class EditMessageDialog(ctk.CTkToplevel):
    def __init__(self, master, app_context, message: ScheduledMessage, on_saved: Callable[[], None]) -> None:
        super().__init__(master)
        self.ctx = app_context
        self.message = message
        self.on_saved = on_saved

        self.title("Edit Scheduled Message")
        self.geometry("480x520")
        self.grab_set()

        ctk.CTkLabel(self, text="Recipient").pack(anchor="w", padx=20, pady=(20, 4))
        self.recipient_entry = ctk.CTkEntry(self)
        self.recipient_entry.insert(0, message.recipient)
        self.recipient_entry.pack(fill="x", padx=20)

        ctk.CTkLabel(self, text="Message").pack(anchor="w", padx=20, pady=(14, 4))
        self.message_box = ctk.CTkTextbox(self, height=160)
        self.message_box.insert("1.0", message.message)
        self.message_box.pack(fill="both", padx=20, expand=True)

        dt_row = ctk.CTkFrame(self, fg_color="transparent")
        dt_row.pack(fill="x", padx=20, pady=14)
        current_date = datetime.strptime(message.send_date, "%Y-%m-%d").date()
        self.date_picker = DateEntry(dt_row, date_pattern="yyyy-mm-dd")
        self.date_picker.set_date(current_date)
        self.date_picker.pack(side="left")

        hour, minute = message.send_time.split(":")
        self.hour_var = ctk.StringVar(value=hour)
        self.minute_var = ctk.StringVar(value=minute)
        ctk.CTkOptionMenu(dt_row, values=[f"{h:02d}" for h in range(24)],
                           variable=self.hour_var, width=70).pack(side="left", padx=(12, 4))
        ctk.CTkOptionMenu(dt_row, values=[f"{m:02d}" for m in (0, 15, 30, 45)],
                           variable=self.minute_var, width=70).pack(side="left", padx=4)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=14)
        ctk.CTkButton(btn_row, text="Cancel", fg_color=COLORS["bg_secondary"],
                      command=self.destroy).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Save Changes", fg_color=COLORS["accent"],
                      text_color=COLORS["bg_primary"], command=self._save).pack(side="left", padx=6)

    def _save(self) -> None:
        recipient = self.recipient_entry.get().strip()
        text = self.message_box.get("1.0", "end-1c")
        send_date = self.date_picker.get_date().strftime("%Y-%m-%d")
        send_time = f"{self.hour_var.get()}:{self.minute_var.get()}"

        error = validate_message_form(recipient, text, send_date, send_time)
        if error:
            self.ctx.show_error("Invalid Message", error)
            return

        self.message.recipient = recipient
        self.message.message = text
        self.message.send_date = send_date
        self.message.send_time = send_time

        self.ctx.db.update_message(self.message)
        self.ctx.scheduler.schedule_message(self.message)  # reschedule with new time
        self.on_saved()
        self.destroy()
