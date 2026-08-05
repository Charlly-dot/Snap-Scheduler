"""
ui/pages/dashboard.py

Overview page: live scheduler status, message counts, and start/pause/stop
controls. Threads the actual start/stop calls so the UI never freezes
while Playwright launches a browser.
"""

from __future__ import annotations

import threading
from datetime import datetime

import customtkinter as ctk

from config.settings import COLORS


class DashboardPage(ctk.CTkFrame):
    def __init__(self, master, app_context, **kwargs) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.ctx = app_context

        header = ctk.CTkLabel(self, text="Dashboard", font=ctk.CTkFont(size=24, weight="bold"))
        header.pack(anchor="w", padx=30, pady=(24, 10))

        self.status_card = self._build_status_card()
        self.status_card.pack(fill="x", padx=30, pady=10)

        stats_row = ctk.CTkFrame(self, fg_color="transparent")
        stats_row.pack(fill="x", padx=30, pady=10)

        self.stat_labels: dict[str, ctk.CTkLabel] = {}
        for key, title in (("pending", "Scheduled"), ("sent", "Sent"), ("failed", "Failed")):
            card = self._build_stat_card(stats_row, title)
            card.pack(side="left", expand=True, fill="both", padx=8)
            self.stat_labels[key] = card.value_label  # type: ignore[attr-defined]

        next_msg_card = ctk.CTkFrame(self, corner_radius=14, fg_color=COLORS["bg_card"])
        next_msg_card.pack(fill="x", padx=30, pady=10)
        ctk.CTkLabel(next_msg_card, text="Next scheduled message", font=ctk.CTkFont(size=13),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=20, pady=(14, 0))
        self.next_message_label = ctk.CTkLabel(
            next_msg_card, text="None scheduled", font=ctk.CTkFont(size=15, weight="bold"))
        self.next_message_label.pack(anchor="w", padx=20, pady=(2, 14))

        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.pack(fill="x", padx=30, pady=20)

        self.start_btn = ctk.CTkButton(controls, text="▶ Start Scheduler", fg_color=COLORS["success"],
                                        command=self._start)
        self.pause_btn = ctk.CTkButton(controls, text="⏸ Pause", fg_color=COLORS["warning"],
                                        command=self._pause)
        self.stop_btn = ctk.CTkButton(controls, text="■ Stop", fg_color=COLORS["danger"],
                                       command=self._stop)
        for b in (self.start_btn, self.pause_btn, self.stop_btn):
            b.pack(side="left", padx=6)

        self._tick_clock()
        self.refresh()

    # ------------------------------------------------------------------ #
    # UI builders
    # ------------------------------------------------------------------ #
    def _build_status_card(self) -> ctk.CTkFrame:
        card = ctk.CTkFrame(self, corner_radius=14, fg_color=COLORS["bg_card"])
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=16)

        self.status_dot = ctk.CTkLabel(row, text="●", font=ctk.CTkFont(size=18), text_color=COLORS["danger"])
        self.status_dot.pack(side="left")
        self.status_text = ctk.CTkLabel(row, text="Scheduler: Stopped", font=ctk.CTkFont(size=16, weight="bold"))
        self.status_text.pack(side="left", padx=(8, 0))

        self.clock_label = ctk.CTkLabel(row, text="", font=ctk.CTkFont(size=14), text_color=COLORS["text_secondary"])
        self.clock_label.pack(side="right")
        return card

    def _build_stat_card(self, master, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(master, corner_radius=14, fg_color=COLORS["bg_card"], height=90)
        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=13),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=18, pady=(14, 0))
        value_label = ctk.CTkLabel(card, text="0", font=ctk.CTkFont(size=26, weight="bold"))
        value_label.pack(anchor="w", padx=18, pady=(0, 14))
        card.value_label = value_label  # type: ignore[attr-defined]
        return card

    # ------------------------------------------------------------------ #
    # Data refresh
    # ------------------------------------------------------------------ #
    def refresh(self) -> None:
        counts = self.ctx.db.counts_by_status()
        self.stat_labels["pending"].configure(text=str(counts.get("pending", 0)))
        self.stat_labels["sent"].configure(text=str(counts.get("sent", 0)))
        self.stat_labels["failed"].configure(text=str(counts.get("failed", 0)))

        pending = self.ctx.db.get_pending_messages()
        if pending:
            nxt = pending[0]
            self.next_message_label.configure(
                text=f"{nxt.recipient} — {nxt.send_date} {nxt.send_time}")
        else:
            self.next_message_label.configure(text="None scheduled")

        self.set_status(self.ctx.scheduler.state)

    def set_status(self, state: str) -> None:
        colors = {"running": COLORS["success"], "paused": COLORS["warning"], "stopped": COLORS["danger"]}
        self.status_dot.configure(text_color=colors.get(state, COLORS["danger"]))
        self.status_text.configure(text=f"Scheduler: {state.capitalize()}")

    def _tick_clock(self) -> None:
        self.clock_label.configure(text=datetime.now().strftime("%A, %d %b %Y — %H:%M:%S"))
        self.after(1000, self._tick_clock)

    # ------------------------------------------------------------------ #
    # Controls (threaded so Playwright launch doesn't freeze the UI)
    # ------------------------------------------------------------------ #
    def _start(self) -> None:
        threading.Thread(target=self._safe_call, args=(self.ctx.scheduler.start,), daemon=True).start()

    def _pause(self) -> None:
        threading.Thread(target=self._safe_call, args=(self.ctx.scheduler.pause,), daemon=True).start()

    def _stop(self) -> None:
        threading.Thread(target=self._safe_call, args=(self.ctx.scheduler.stop,), daemon=True).start()

    def _safe_call(self, fn) -> None:
        try:
            fn()
        except Exception as exc:
            self.ctx.show_error("Scheduler Error", str(exc))
        finally:
            self.after(0, self.refresh)
