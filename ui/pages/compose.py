"""
ui/pages/compose.py

Message composition page: recipient, message body, date/time pickers,
optional delay, recurrence, and Schedule / Clear / Preview actions.
"""

from __future__ import annotations

from datetime import date

import customtkinter as ctk
from tkcalendar import DateEntry

from config.settings import COLORS, RECURRENCE_NONE, RECURRENCE_DAILY, RECURRENCE_WEEKLY, RECURRENCE_MONTHLY
from database.models import ScheduledMessage
from utils.validators import validate_message_form, MAX_MESSAGE_LENGTH

RECURRENCE_OPTIONS = {
    "Does not repeat": RECURRENCE_NONE,
    "Daily": RECURRENCE_DAILY,
    "Weekly": RECURRENCE_WEEKLY,
    "Monthly": RECURRENCE_MONTHLY,
}


class ComposePage(ctk.CTkFrame):
    def __init__(self, master, app_context, **kwargs) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.ctx = app_context

        ctk.CTkLabel(self, text="Compose", font=ctk.CTkFont(size=24, weight="bold")).pack(
            anchor="w", padx=30, pady=(24, 10))

        form = ctk.CTkFrame(self, corner_radius=14, fg_color=COLORS["bg_card"])
        form.pack(fill="both", expand=True, padx=30, pady=10)
        form.grid_columnconfigure(1, weight=1)

        # Recipient ----------------------------------------------------
        ctk.CTkLabel(form, text="Recipient").grid(row=0, column=0, sticky="w", padx=20, pady=(20, 6))
        self.recipient_entry = ctk.CTkEntry(form, placeholder_text="Snapchat username")
        self.recipient_entry.grid(row=0, column=1, sticky="ew", padx=20, pady=(20, 6))

        # Message --------------------------------------------------------
        ctk.CTkLabel(form, text="Message").grid(row=1, column=0, sticky="nw", padx=20, pady=6)
        self.message_box = ctk.CTkTextbox(form, height=160)
        self.message_box.grid(row=1, column=1, sticky="ew", padx=20, pady=6)
        self.message_box.bind("<KeyRelease>", self._update_char_count)

        self.char_count_label = ctk.CTkLabel(form, text=f"0 / {MAX_MESSAGE_LENGTH}",
                                              text_color=COLORS["text_secondary"], font=ctk.CTkFont(size=11))
        self.char_count_label.grid(row=2, column=1, sticky="e", padx=20)

        # Date / time ------------------------------------------------------
        dt_row = ctk.CTkFrame(form, fg_color="transparent")
        dt_row.grid(row=3, column=1, sticky="ew", padx=20, pady=10)

        ctk.CTkLabel(form, text="Date & Time").grid(row=3, column=0, sticky="w", padx=20)
        self.date_picker = DateEntry(dt_row, date_pattern="yyyy-mm-dd", mindate=date.today())
        self.date_picker.pack(side="left")

        self.hour_var = ctk.StringVar(value="12")
        self.minute_var = ctk.StringVar(value="00")
        ctk.CTkOptionMenu(dt_row, values=[f"{h:02d}" for h in range(24)],
                           variable=self.hour_var, width=70).pack(side="left", padx=(12, 4))
        ctk.CTkLabel(dt_row, text=":").pack(side="left")
        ctk.CTkOptionMenu(dt_row, values=[f"{m:02d}" for m in (0, 15, 30, 45)],
                           variable=self.minute_var, width=70).pack(side="left", padx=4)

        # Delay + recurrence ------------------------------------------------
        extra_row = ctk.CTkFrame(form, fg_color="transparent")
        extra_row.grid(row=4, column=1, sticky="ew", padx=20, pady=10)
        ctk.CTkLabel(form, text="Options").grid(row=4, column=0, sticky="w", padx=20)

        ctk.CTkLabel(extra_row, text="Delay before send (sec):").pack(side="left")
        self.delay_entry = ctk.CTkEntry(extra_row, width=70)
        self.delay_entry.insert(0, "0")
        self.delay_entry.pack(side="left", padx=(6, 20))

        ctk.CTkLabel(extra_row, text="Repeat:").pack(side="left")
        self.recurrence_var = ctk.StringVar(value="Does not repeat")
        ctk.CTkOptionMenu(extra_row, values=list(RECURRENCE_OPTIONS.keys()),
                           variable=self.recurrence_var, width=150).pack(side="left", padx=6)

        # Buttons -----------------------------------------------------------
        btn_row = ctk.CTkFrame(form, fg_color="transparent")
        btn_row.grid(row=5, column=1, sticky="e", padx=20, pady=20)

        ctk.CTkButton(btn_row, text="Preview", fg_color=COLORS["bg_secondary"],
                      command=self._preview).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Clear", fg_color=COLORS["danger"],
                      command=self._clear).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Schedule", fg_color=COLORS["accent"],
                      text_color=COLORS["bg_primary"], command=self._schedule).pack(side="left", padx=6)

    # ------------------------------------------------------------------ #
    def _update_char_count(self, _event=None) -> None:
        length = len(self.message_box.get("1.0", "end-1c"))
        self.char_count_label.configure(text=f"{length} / {MAX_MESSAGE_LENGTH}")

    def _collect_form(self) -> dict:
        return {
            "recipient": self.recipient_entry.get().strip(),
            "message": self.message_box.get("1.0", "end-1c"),
            "send_date": self.date_picker.get_date().strftime("%Y-%m-%d"),
            "send_time": f"{self.hour_var.get()}:{self.minute_var.get()}",
            "delay_seconds": int(self.delay_entry.get() or 0),
            "recurrence": RECURRENCE_OPTIONS[self.recurrence_var.get()],
        }

    def _preview(self) -> None:
        data = self._collect_form()
        preview = f"To: {data['recipient']}\nWhen: {data['send_date']} {data['send_time']}\n\n{data['message']}"
        self.ctx.show_info("Message Preview", preview)

    def _clear(self) -> None:
        self.recipient_entry.delete(0, "end")
        self.message_box.delete("1.0", "end")
        self.delay_entry.delete(0, "end")
        self.delay_entry.insert(0, "0")
        self.recurrence_var.set("Does not repeat")
        self._update_char_count()

    def _schedule(self) -> None:
        data = self._collect_form()
        error = validate_message_form(data["recipient"], data["message"], data["send_date"], data["send_time"])
        if error:
            self.ctx.show_error("Invalid Message", error)
            return

        msg = ScheduledMessage(**data)
        msg.id = self.ctx.db.add_message(msg)
        try:
            self.ctx.scheduler.schedule_message(msg)
        except Exception as exc:
            self.ctx.show_error("Scheduling Error", f"Message was saved but could not be scheduled: {exc}")
            return

        self.ctx.show_info("Scheduled", f"Message to {msg.recipient} scheduled for {msg.send_date} {msg.send_time}.")
        self._clear()
        self.ctx.refresh_all()
