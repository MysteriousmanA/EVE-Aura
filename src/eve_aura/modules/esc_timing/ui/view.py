# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, messagebox

from ..config.options import (
    FACTIONS,
    TYPE_ROW_TOP,
    TYPE_ROW_BOTTOM,
    DEFAULT_FACTION,
    DEFAULT_TYPE,
)
from ..services.logic import get_default_delta_days, calculate_expiry


class EscTimingView:
    """远征计时模块视图（可嵌入）"""

    def __init__(self, parent):
        self.parent = parent
        self.frame = ttk.Frame(parent, padding=12)
        self._build_ui()

    def _build_ui(self):
        main = self.frame
        options_frame = ttk.LabelFrame(main, text="远征选项", padding=10)
        options_frame.pack(fill=tk.X, pady=(0, 10))

        self.faction_var = tk.StringVar(value=DEFAULT_FACTION)
        self.type_var = tk.StringVar(value=DEFAULT_TYPE)
        self.type_var.trace_add("write", self._on_type_change)

        faction_row = ttk.Frame(options_frame)
        faction_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(faction_row, text="远征势力").pack(side=tk.LEFT, padx=(0, 6))
        for label in FACTIONS:
            ttk.Radiobutton(
                faction_row,
                text=label,
                value=label,
                variable=self.faction_var,
            ).pack(side=tk.LEFT, padx=(0, 6))

        type_row_top = ttk.Frame(options_frame)
        type_row_top.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(type_row_top, text="远征类型").pack(side=tk.LEFT, padx=(0, 6))
        for label in TYPE_ROW_TOP:
            ttk.Radiobutton(
                type_row_top,
                text=label,
                value=label,
                variable=self.type_var,
            ).pack(side=tk.LEFT, padx=(0, 6))

        type_row_bottom = ttk.Frame(options_frame)
        type_row_bottom.pack(fill=tk.X)
        ttk.Label(type_row_bottom, text="").pack(side=tk.LEFT, padx=(0, 6))
        for label in TYPE_ROW_BOTTOM:
            ttk.Radiobutton(
                type_row_bottom,
                text=label,
                value=label,
                variable=self.type_var,
            ).pack(side=tk.LEFT, padx=(0, 6))

        now_frame = ttk.LabelFrame(main, text="当前时间", padding=10)
        now_frame.pack(fill=tk.X, pady=(0, 10))

        self.month_var = tk.StringVar()
        self.day_var = tk.StringVar()
        self.hour_var = tk.StringVar()
        self.minute_var = tk.StringVar()

        self.month_entry = ttk.Entry(now_frame, width=4, textvariable=self.month_var)
        self.month_entry.pack(side=tk.LEFT, padx=(0, 4))
        ttk.Label(now_frame, text="月").pack(side=tk.LEFT, padx=(0, 10))

        self.day_entry = ttk.Entry(now_frame, width=4, textvariable=self.day_var)
        self.day_entry.pack(side=tk.LEFT, padx=(0, 4))
        ttk.Label(now_frame, text="日").pack(side=tk.LEFT, padx=(0, 10))

        self.hour_entry = ttk.Entry(now_frame, width=4, textvariable=self.hour_var)
        self.hour_entry.pack(side=tk.LEFT, padx=(0, 4))
        ttk.Label(now_frame, text="时").pack(side=tk.LEFT, padx=(0, 10))

        self.minute_entry = ttk.Entry(now_frame, width=4, textvariable=self.minute_var)
        self.minute_entry.pack(side=tk.LEFT, padx=(0, 4))
        ttk.Label(now_frame, text="分").pack(side=tk.LEFT, padx=(0, 10))

        ttk.Button(now_frame, text="同步当前时间", command=self._sync_now).pack(
            side=tk.LEFT, padx=8
        )

        delta_frame = ttk.LabelFrame(main, text="距离到期时间", padding=10)
        delta_frame.pack(fill=tk.X, pady=(0, 10))

        self.delta_days_var = tk.StringVar(value="0")
        self.delta_hours_var = tk.StringVar(value="0")
        self.delta_minutes_var = tk.StringVar(value="0")

        self.delta_days_entry = ttk.Entry(delta_frame, width=4, textvariable=self.delta_days_var)
        self.delta_days_entry.pack(side=tk.LEFT, padx=(0, 4))
        ttk.Label(delta_frame, text="天").pack(side=tk.LEFT, padx=(0, 10))

        self.delta_hours_entry = ttk.Entry(delta_frame, width=4, textvariable=self.delta_hours_var)
        self.delta_hours_entry.pack(side=tk.LEFT, padx=(0, 4))
        ttk.Label(delta_frame, text="时").pack(side=tk.LEFT, padx=(0, 10))

        self.delta_minutes_entry = ttk.Entry(delta_frame, width=4, textvariable=self.delta_minutes_var)
        self.delta_minutes_entry.pack(side=tk.LEFT, padx=(0, 4))
        ttk.Label(delta_frame, text="分").pack(side=tk.LEFT, padx=(0, 10))

        action_frame = ttk.Frame(main)
        action_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Button(action_frame, text="计算", command=self._calculate).pack(side=tk.LEFT)

        result_frame = ttk.LabelFrame(main, text="计算结果", padding=10)
        result_frame.pack(fill=tk.X)
        self.result_text = tk.Text(result_frame, height=3, width=40, wrap="word")
        self.result_text.pack(fill=tk.X)
        self.result_text.configure(state="disabled")

        copy_frame = ttk.Frame(main)
        copy_frame.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(copy_frame, text="复制到剪贴板", command=self._copy_result).pack(side=tk.LEFT)

        self.result_value = ""

    def _sync_now(self):
        from datetime import datetime
        now = datetime.now()
        self.month_var.set(str(now.month))
        self.day_var.set(str(now.day))
        self.hour_var.set(str(now.hour))
        self.minute_var.set(str(now.minute))

    def _on_type_change(self, *_):
        self.delta_days_var.set(str(get_default_delta_days(self.type_var.get())))

    def _calculate(self):
        try:
            month = int(self.month_var.get())
            day = int(self.day_var.get())
            hour = int(self.hour_var.get())
            minute = int(self.minute_var.get())

            delta_days = int(self.delta_days_var.get())
            delta_hours = int(self.delta_hours_var.get())
            delta_minutes = int(self.delta_minutes_var.get())
        except ValueError:
            messagebox.showerror("错误", "请输入有效数字")
            return

        try:
            result = calculate_expiry(month, day, hour, minute, delta_days, delta_hours, delta_minutes)
        except ValueError:
            messagebox.showerror("错误", "当前时间输入不合法")
            return

        faction = self.faction_var.get().strip() or DEFAULT_FACTION
        esc_type = self.type_var.get().strip() or "1-10"
        self._set_result_text(
            f"{faction}{esc_type} {result.month}月{result.day}日{result.hour}时{result.minute}分过期"
        )

    def _set_result_text(self, text):
        self.result_value = text
        self.result_text.configure(state="normal")
        self.result_text.delete("1.0", tk.END)
        self.result_text.insert("1.0", text)
        self.result_text.configure(state="disabled")

    def _copy_result(self):
        if not self.result_value:
            return
        self.frame.clipboard_clear()
        self.frame.clipboard_append(self.result_value)
        self.frame.update_idletasks()
