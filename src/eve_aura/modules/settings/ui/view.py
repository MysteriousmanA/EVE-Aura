# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk

class SettingsView:
    """软件设置模块视图（嵌入式）"""

    def __init__(self, parent, controller):
        self.parent = parent
        self.controller = controller
        self.frame = ttk.Frame(parent, padding="8")
        self._build_ui()

    def _build_ui(self):
        controller = self.controller
        settings_frame = self.frame

        options_frame = ttk.LabelFrame(settings_frame, text="选项", padding="8")
        options_frame.pack(fill=tk.X, pady=(0, 8))
        controller.tray_checkbox = ttk.Checkbutton(
            options_frame,
            text="最小化到托盘",
            variable=controller.minimize_to_tray_enabled,
            command=controller.on_tray_setting_change,
        )
        controller.tray_checkbox.pack(anchor="w")
        controller.alert_popup_checkbox = ttk.Checkbutton(
            options_frame,
            text="预警时弹出窗口",
            variable=controller.alert_popup_window_var,
            command=controller.on_alert_popup_change,
        )
        controller.alert_popup_checkbox.pack(anchor="w")

        quick_start_frame = ttk.LabelFrame(settings_frame, text="快速启动选项", padding="8")
        quick_start_frame.pack(fill=tk.X, pady=(0, 8))
        controller.auto_start_alert_check = ttk.Checkbutton(
            quick_start_frame,
            text="启动时自动开启预警监控",
            variable=controller.auto_start_alert,
            command=controller.save_settings,
        )
        controller.auto_start_alert_check.pack(anchor="w")
        controller.auto_start_rat_helper_check = ttk.Checkbutton(
            quick_start_frame,
            text="启动时自动开启刷怪助手",
            variable=controller.auto_start_rat_helper,
            command=controller.save_settings,
        )
        controller.auto_start_rat_helper_check.pack(anchor="w")
        controller.auto_place_window_check = ttk.Checkbutton(
            quick_start_frame,
            text="启动时自动放置小窗（恢复至首个预设）",
            variable=controller.auto_place_window,
            command=controller.save_settings,
        )
        controller.auto_place_window_check.pack(anchor="w")

        tools_frame = ttk.LabelFrame(settings_frame, text="工具", padding="8")
        tools_frame.pack(fill=tk.X)
        ttk.Button(tools_frame, text="清除设置缓存", command=controller.clear_settings_cache).pack(
            side=tk.LEFT, padx=5
        )
        ttk.Button(tools_frame, text="恢复默认", command=controller.reset_to_defaults).pack(
            side=tk.LEFT, padx=5
        )
