# -*- coding: utf-8 -*-
"""Threat Check view — query a character's danger ratio by name."""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from eve_aura.core.design import DANGER_RED, SUCCESS_GREEN
from eve_aura.ui.collapsible import CollapsibleSection

from ..services.zkb_api import ZkbError, fetch_danger_ratio_by_name

THRESHOLD = 50


def _color_for(ratio: int) -> str:
    """Return the foreground color for a danger ratio."""
    return DANGER_RED if ratio >= THRESHOLD else SUCCESS_GREEN


class ThreatCheckView:
    """Threat Check module view (embeddable)."""

    def __init__(self, parent, config_manager=None):
        self.parent = parent
        self.config_manager = config_manager
        self.frame = ttk.Frame(parent, padding=12)
        self._build_ui()

    def _build_ui(self):
        main = self.frame

        header = CollapsibleSection(main, "威胁判断", config_manager=self.config_manager, namespace="threat_check")
        header.pack(fill=tk.X, pady=(0, 0))

        row = ttk.Frame(header.body)
        row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(row, text="角色名").pack(side=tk.LEFT, padx=(0, 6))
        self.name_var = tk.StringVar()
        self.name_entry = ttk.Entry(row, textvariable=self.name_var, width=28)
        self.name_entry.pack(side=tk.LEFT, padx=(0, 8))
        self.name_entry.bind("<Return>", lambda _event: self._query())

        self.query_btn = ttk.Button(row, text="查询", command=self._query)
        self.query_btn.pack(side=tk.LEFT)

        help_label = ttk.Label(
            header.body,
            text="输入角色名，查询其在 zKillboard 的威胁指数（Danger Ratio，0-100）。低于 50 为绿色，高于或等于 50 为红色。",
            foreground="gray",
            wraplength=420,
        )
        help_label.pack(fill=tk.X, pady=(4, 0))

        self.status_label = ttk.Label(header.body, text="就绪", foreground="gray")
        self.status_label.pack(anchor=tk.W, pady=(10, 0))

        self.result_label = tk.Label(
            header.body,
            text="",
            font=("Microsoft YaHei", 14, "bold"),
            anchor="w",
            justify="left",
        )
        self.result_label.pack(fill=tk.X, pady=(8, 0))

    def _set_busy(self, busy: bool) -> None:
        self.query_btn.configure(state="disabled" if busy else "normal")
        self.name_entry.configure(state="disabled" if busy else "normal")

    def _query(self) -> None:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "请输入角色名")
            return
        self._set_busy(True)
        self.status_label.configure(text="查询中…", foreground="gray")
        self.result_label.configure(text="", fg="gray")
        threading.Thread(target=self._worker, args=(name,), daemon=True).start()

    def _worker(self, name: str) -> None:
        try:
            display_name, character_id, ratio = fetch_danger_ratio_by_name(name)
        except ZkbError as exc:
            self.frame.after(0, self._show_error, str(exc))
            return
        except Exception as exc:  # noqa: BLE001 — surface unexpected failures
            self.frame.after(0, self._show_error, f"查询失败：{exc}")
            return
        self.frame.after(0, self._show_result, display_name, character_id, ratio)

    def _show_result(self, display_name: str, character_id: int, ratio: int) -> None:
        color = _color_for(ratio)
        self._set_busy(False)
        self.status_label.configure(
            text=f"角色：{display_name}（ID {character_id}）",
            foreground="gray",
        )
        self.result_label.configure(
            text=f"{display_name} 的威胁指数：{ratio}",
            fg=color,
        )

    def _show_error(self, message: str) -> None:
        self._set_busy(False)
        self.status_label.configure(text="查询失败", foreground=DANGER_RED)
        self.result_label.configure(text=message, fg=DANGER_RED)
