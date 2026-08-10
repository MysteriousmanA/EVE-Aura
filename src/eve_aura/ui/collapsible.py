# -*- coding: utf-8 -*-
"""Reusable collapsible section widget for module pages.

A :class:`~ttk.LabelFrame` whose header doubles as a collapse toggle —
click the header to fold/unfold the body.  Module pages that grow tall
(日志区、实时画面等) can pack the sections into this widget so the
essentials stay visible and the rest folds away.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from eve_aura.utils.fonts import scaled_font

_OPEN_ARROW = "▾"
_CLOSED_ARROW = "▸"

# Dedicated config namespace for section collapse states so they can never
# collide with module-owned config keys (some modules overwrite their whole
# namespace via ``save()``, which would silently wipe per-section flags).
_COLLAPSE_NAMESPACE = "ui_sections"


class CollapsibleSection(ttk.LabelFrame):
    """LabelFrame with a click-to-toggle header.

    Usage::

        section = CollapsibleSection(parent, "日志", collapsed=True)
        section.pack(fill=tk.BOTH, expand=True)
        ttk.Label(section.body, text="...").pack(...)

    Content goes into :attr:`body`.

    When ``config_manager`` and ``namespace`` (the owning module id) are
    supplied, the collapsed state is persisted (key ``<namespace>.<text>``
    in the dedicated ``ui_sections`` namespace) so the section reopens the
    way the user left it across restarts.
    """

    def __init__(
        self,
        parent,
        text: str = "",
        *,
        collapsed: bool = False,
        on_toggle=None,
        padding=(6, 4),
        config_manager=None,
        namespace: str | None = None,
        **kwargs,
    ):
        super().__init__(parent, text="", padding=padding, **kwargs)
        self._text = text
        self._collapsed = False
        self._on_toggle = on_toggle
        self._config_manager = config_manager
        self._namespace = namespace

        if config_manager is not None and namespace is not None:
            try:
                saved = config_manager.get(
                    _COLLAPSE_NAMESPACE, f"{namespace}.{text}"
                )
                if isinstance(saved, bool):
                    collapsed = saved
            except Exception:
                pass

        self._header_btn = tk.Button(
            self,
            text=f"{_CLOSED_ARROW if collapsed else _OPEN_ARROW} {text}",
            command=self.toggle,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            anchor="w",
            padx=0,
            pady=2,
            cursor="hand2",
            font=scaled_font(0.95, bold=True),
        )
        self._header_btn.pack(fill=tk.X)

        self.body = ttk.Frame(self)
        self.body.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

        if collapsed:
            self.set_collapsed(True)

    @property
    def is_collapsed(self) -> bool:
        return self._collapsed

    def toggle(self) -> None:
        self.set_collapsed(not self._collapsed)

    def set_collapsed(self, collapsed: bool) -> None:
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        if collapsed:
            self.body.pack_forget()
            self._header_btn.configure(text=f"{_CLOSED_ARROW} {self._text}")
        else:
            self.body.pack(fill=tk.BOTH, expand=True, pady=(4, 0))
            self._header_btn.configure(text=f"{_OPEN_ARROW} {self._text}")
        if self._config_manager is not None and self._namespace is not None:
            try:
                self._config_manager.set(
                    _COLLAPSE_NAMESPACE,
                    f"{self._namespace}.{self._text}",
                    collapsed,
                )
            except Exception:
                pass
        if self._on_toggle is not None:
            self._on_toggle(self._collapsed)
