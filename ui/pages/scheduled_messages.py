"""
ui/pages/scheduled_messages.py

Table of all scheduled messages with search, status filter, sorting, and
per-row actions (Edit, Delete, Send Now, Duplicate).
"""

from __future__ import annotations

from tkinter import ttk
import customtkinter as ctk

from config.settings import COLORS, ALL_STATUSES
from database.models import ScheduledMessage


class ScheduledMessagesPage(ctk.CTkFrame):
    def __init__(self, master, app_context, **kwargs) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.ctx = app_context
        self._all_messages: list[ScheduledMessage] = []

        ctk.CTkLabel(self, text="Scheduled Messages", font=ctk.CTkFont(size=24, weight="bold")).pack(
            anchor="w", padx=30, pady=(24, 10))

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=30)

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._apply_filters())
        ctk.CTkEntry(toolbar, textvariable=self.search_var, placeholder_text="Search by recipient or message...",
                     width=280).pack(side="left")

        self.status_filter_var = ctk.StringVar(value="All")
        ctk.CTkOptionMenu(toolbar, values=["All", *ALL_STATUSES], variable=self.status_filter_var,
                          command=lambda _v: self._apply_filters()).pack(side="left", padx=10)

        self.sort_var = ctk.StringVar(value="Date ↑")
        ctk.CTkOptionMenu(toolbar, values=["Date ↑", "Date ↓"], variable=self.sort_var,
                          command=lambda _v: self._apply_filters()).pack(side="left", padx=10)

        ctk.CTkButton(toolbar, text="↻ Refresh", width=90, command=self.refresh).pack(side="right")

        table_frame = ctk.CTkFrame(self, corner_radius=14, fg_color=COLORS["bg_card"])
        table_frame.pack(fill="both", expand=True, padx=30, pady=14)

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", background=COLORS["bg_card"], fieldbackground=COLORS["bg_card"],
                        foreground=COLORS["text_primary"], rowheight=30, borderwidth=0)
        style.configure("Treeview.Heading", background=COLORS["bg_secondary"],
                        foreground=COLORS["text_secondary"], borderwidth=0)
        style.map("Treeview", background=[("selected", COLORS["accent"])],
                  foreground=[("selected", COLORS["bg_primary"])])

        columns = ("recipient", "preview", "date", "time", "status")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=16)
        for col, label, width in (
            ("recipient", "Recipient", 150), ("preview", "Message", 320),
            ("date", "Date", 100), ("time", "Time", 80), ("status", "Status", 100),
        ):
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=10, pady=10, side="left")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side="left", fill="y")

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=30, pady=(0, 20))
        self.edit_btn = ctk.CTkButton(actions, text="Edit", command=self._edit_selected, state="disabled")
        self.delete_btn = ctk.CTkButton(actions, text="Delete", fg_color=COLORS["danger"],
                                        command=self._delete_selected, state="disabled")
        self.send_now_btn = ctk.CTkButton(actions, text="Send Now", fg_color=COLORS["success"],
                                          command=self._send_now_selected, state="disabled")
        self.duplicate_btn = ctk.CTkButton(actions, text="Duplicate", command=self._duplicate_selected,
                                           state="disabled")
        for b in (self.edit_btn, self.delete_btn, self.send_now_btn, self.duplicate_btn):
            b.pack(side="left", padx=6)

        self.refresh()

    # ------------------------------------------------------------------ #
    def refresh(self) -> None:
        self._all_messages = self.ctx.db.get_all_messages()
        self._apply_filters()

    def _apply_filters(self) -> None:
        query = self.search_var.get().lower().strip()
        status = self.status_filter_var.get()

        rows = [
            m for m in self._all_messages
            if (not query or query in m.recipient.lower() or query in m.message.lower())
            and (status == "All" or m.status == status)
        ]
        reverse = self.sort_var.get() == "Date ↓"
        rows.sort(key=lambda m: (m.send_date, m.send_time), reverse=reverse)

        self.tree.delete(*self.tree.get_children())
        for m in rows:
            self.tree.insert("", "end", iid=str(m.id),
                              values=(m.recipient, m.preview, m.send_date, m.send_time, m.status))

    def _selected_message(self) -> ScheduledMessage | None:
        selection = self.tree.selection()
        if not selection:
            return None
        return self.ctx.db.get_message(int(selection[0]))

    def _on_select(self, _event=None) -> None:
        has_selection = bool(self.tree.selection())
        state = "normal" if has_selection else "disabled"
        for b in (self.edit_btn, self.delete_btn, self.send_now_btn, self.duplicate_btn):
            b.configure(state=state)

    # ------------------------------------------------------------------ #
    def _edit_selected(self) -> None:
        msg = self._selected_message()
        if msg:
            self.ctx.open_edit_dialog(msg, on_saved=self.refresh)

    def _delete_selected(self) -> None:
        msg = self._selected_message()
        if not msg or msg.id is None:
            return
        if self.ctx.confirm("Delete Message", f"Delete the scheduled message to {msg.recipient}?"):
            self.ctx.scheduler.cancel_message(msg)
            self.ctx.db.delete_message(msg.id)
            self.refresh()

    def _send_now_selected(self) -> None:
        msg = self._selected_message()
        if msg and msg.id is not None:
            self.ctx.scheduler.send_now(msg.id)
            self.ctx.show_info("Send Now", f"Sending message to {msg.recipient} now.")
            self.refresh()

    def _duplicate_selected(self) -> None:
        msg = self._selected_message()
        if not msg:
            return
        clone = ScheduledMessage(
            recipient=msg.recipient, message=msg.message, send_date=msg.send_date,
            send_time=msg.send_time, delay_seconds=msg.delay_seconds, recurrence=msg.recurrence,
        )
        clone.id = self.ctx.db.add_message(clone)
        self.refresh()
