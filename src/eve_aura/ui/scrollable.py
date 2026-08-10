# -*- coding: utf-8 -*-
"""Reusable vertical-scrollable container for module pages.

Module pages whose content can exceed the available height wrap their
content in a :class:`ScrollableFrame` so the page itself scrolls instead
of being cut off.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Optional


class ScrollableFrame(ttk.Frame):
    """A frame whose content scrolls vertically when it overflows.

    Usage::

        scroll = ScrollableFrame(parent)
        scroll.pack(fill=tk.BOTH, expand=True)
        ttk.Label(scroll.body, text="...").pack(...)

    Content goes into :attr:`body`; its width always matches the visible
    width, only the height scrolls.  Mouse-wheel scrolling works over the
    content area and its children (the toplevel binding filters by
    ancestry, so multiple pages can each own their own scrollable).
    """

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)

        self._vbar = ttk.Scrollbar(self, orient="vertical")
        self._vbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.canvas = tk.Canvas(
            self,
            highlightthickness=0,
            borderwidth=0,
            yscrollcommand=self._vbar.set,
        )
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._vbar.configure(command=self.canvas.yview)

        self.body = ttk.Frame(self.canvas)
        self._body_item = self.canvas.create_window(
            (0, 0), window=self.body, anchor="nw"
        )

        self.body.bind("<Configure>", self._on_body_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        # Wheel scrolling: bind directly on canvas/body, plus a toplevel
        # binding so wheel events over child widgets still scroll the page.
        # Each handler only scrolls when the event comes from inside
        # *this* scrollable, so several pages may coexist on one root.
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.body.bind("<MouseWheel>", self._on_wheel)
        self.winfo_toplevel().bind("<MouseWheel>", self._on_wheel)

    # ── geometry sync ───────────────────────────────────────────────

    def _on_body_configure(self, _event) -> None:
        region = self.canvas.bbox("all")
        if region is not None:
            self.canvas.configure(scrollregion=region)

    def _on_canvas_configure(self, event) -> None:
        # Keep the content width pinned to the visible width.
        self.canvas.itemconfigure(self._body_item, width=event.width)

    # ── wheel scrolling ─────────────────────────────────────────────

    def _on_wheel(self, event) -> Optional[str]:
        if not self._contains(event.widget):
            return None
        delta = getattr(event, "delta", 0)
        if not delta:
            return None
        self.canvas.yview_scroll(-int(delta / 120), "units")
        return "break"

    def _contains(self, widget) -> bool:
        """True when ``widget`` lies inside this scrollable's content."""
        while widget is not None:
            if widget is self.body or widget is self.canvas:
                return True
            widget = getattr(widget, "master", None)
        return False
