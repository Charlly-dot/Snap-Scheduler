"""
ui/components/sidebar.py

Left-hand navigation sidebar. Emits a callback when the user selects a page.
"""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from config.settings import COLORS, APP_NAME

NAV_ITEMS = ("Dashboard", "Compose", "Scheduled Messages", "Logs", "Settings")


class Sidebar(ctk.CTkFrame):
    def __init__(self, master, on_navigate: Callable[[str], None], **kwargs) -> None:
        super().__init__(master, width=220, corner_radius=0, fg_color=COLORS["bg_secondary"], **kwargs)
        self.on_navigate = on_navigate
        self._buttons: dict[str, ctk.CTkButton] = {}
        self._active = NAV_ITEMS[0]

        self.grid_rowconfigure(len(NAV_ITEMS) + 2, weight=1)
        self.pack_propagate(False)

        title = ctk.CTkLabel(
            self, text=f"👻 {APP_NAME}", font=ctk.CTkFont(size=18, weight="bold"),
            text_color=COLORS["text_primary"],
        )
        title.grid(row=0, column=0, padx=20, pady=(24, 30), sticky="w")

        for i, item in enumerate(NAV_ITEMS, start=1):
            btn = ctk.CTkButton(
                self, text=item, anchor="w", corner_radius=10, height=42,
                fg_color="transparent", hover_color=COLORS["bg_card"],
                text_color=COLORS["text_secondary"], font=ctk.CTkFont(size=14),
                command=lambda name=item: self._select(name),
            )
            btn.grid(row=i, column=0, padx=14, pady=4, sticky="ew")
            self._buttons[item] = btn

        self.grid_columnconfigure(0, weight=1)
        self._select(NAV_ITEMS[0])

    def _select(self, name: str) -> None:
        self._active = name
        for label, btn in self._buttons.items():
            selected = label == name
            btn.configure(
                fg_color=COLORS["accent"] if selected else "transparent",
                text_color=COLORS["bg_primary"] if selected else COLORS["text_secondary"],
            )
        self.on_navigate(name)
