"""
ui/pages/logs_page.py

Displays scheduler/automation logs stored in the database, with search,
export, and clear.
"""

from __future__ import annotations

from tkinter import filedialog
import customtkinter as ctk

from config.settings import COLORS


class LogsPage(ctk.CTkFrame):
    def __init__(self, master, app_context, **kwargs) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.ctx = app_context

        ctk.CTkLabel(self, text="Logs", font=ctk.CTkFont(size=24, weight="bold")).pack(
            anchor="w", padx=30, pady=(24, 10))

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=30)

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        ctk.CTkEntry(toolbar, textvariable=self.search_var, placeholder_text="Search logs...",
                     width=280).pack(side="left")

        ctk.CTkButton(toolbar, text="Export", command=self._export).pack(side="right", padx=6)
        ctk.CTkButton(toolbar, text="Clear", fg_color=COLORS["danger"], command=self._clear).pack(
            side="right", padx=6)
        ctk.CTkButton(toolbar, text="↻ Refresh", command=self.refresh).pack(side="right", padx=6)

        self.textbox = ctk.CTkTextbox(self, fg_color=COLORS["bg_card"], font=("Consolas", 12))
        self.textbox.pack(fill="both", expand=True, padx=30, pady=14)

        self.refresh()

    def refresh(self) -> None:
        entries = self.ctx.db.get_logs(search=self.search_var.get().strip())
        self.textbox.configure(state="normal")
        self.textbox.delete("1.0", "end")
        for entry in reversed(entries):
            self.textbox.insert("end", f"[{entry.created_at}] {entry.level:<8} {entry.source}: {entry.message}\n")
        self.textbox.configure(state="disabled")

    def _export(self) -> None:
        dest = filedialog.asksaveasfilename(defaultextension=".txt", initialfile="snap_scheduler_logs.txt")
        if dest:
            with open(dest, "w", encoding="utf-8") as f:
                f.write(self.textbox.get("1.0", "end"))
            self.ctx.show_info("Export Complete", f"Logs exported to {dest}")

    def _clear(self) -> None:
        if self.ctx.confirm("Clear Logs", "This will permanently delete all stored logs. Continue?"):
            self.ctx.db.clear_logs()
            self.refresh()
