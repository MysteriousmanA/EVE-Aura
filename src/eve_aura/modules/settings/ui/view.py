# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk

from eve_aura.ui.collapsible import CollapsibleSection

class SettingsView:
    """软件设置模块视图（嵌入式）"""

    def __init__(self, parent, controller, config_manager=None):
        self.parent = parent
        self.controller = controller
        self.config_manager = config_manager
        self.frame = ttk.Frame(parent, padding="8")
        self._build_ui()

    def _build_ui(self):
        controller = self.controller
        settings_frame = self.frame
        config_manager = self.config_manager

        options_frame = CollapsibleSection(settings_frame, "选项", config_manager=config_manager, namespace="settings")
        options_frame.pack(fill=tk.X, pady=(0, 0))
        controller.tray_checkbox = ttk.Checkbutton(
            options_frame.body,
            text="最小化到托盘",
            variable=controller.minimize_to_tray_enabled,
            command=controller.on_tray_setting_change,
        )
        controller.tray_checkbox.pack(anchor="w")
        controller.alert_popup_checkbox = ttk.Checkbutton(
            options_frame.body,
            text="预警时弹出窗口",
            variable=controller.alert_popup_window_var,
            command=controller.on_alert_popup_change,
        )
        controller.alert_popup_checkbox.pack(anchor="w")

        quick_start_frame = CollapsibleSection(settings_frame, "快速启动选项", config_manager=config_manager, namespace="settings")
        quick_start_frame.pack(fill=tk.X, pady=(0, 0))
        controller.auto_start_alert_check = ttk.Checkbutton(
            quick_start_frame.body,
            text="启动时自动开启预警监控",
            variable=controller.auto_start_alert,
            command=controller.save_settings,
        )
        controller.auto_start_alert_check.pack(anchor="w")
        controller.auto_start_rat_helper_check = ttk.Checkbutton(
            quick_start_frame.body,
            text="启动时自动开启刷怪助手",
            variable=controller.auto_start_rat_helper,
            command=controller.save_settings,
        )
        controller.auto_start_rat_helper_check.pack(anchor="w")
        controller.auto_place_window_check = ttk.Checkbutton(
            quick_start_frame.body,
            text="启动时自动放置小窗（恢复至首个预设）",
            variable=controller.auto_place_window,
            command=controller.save_settings,
        )
        controller.auto_place_window_check.pack(anchor="w")

        tools_frame = CollapsibleSection(settings_frame, "工具", config_manager=config_manager, namespace="settings")
        tools_frame.pack(fill=tk.X, pady=(0, 0))
        ttk.Button(tools_frame.body, text="清除设置缓存", command=controller.clear_settings_cache).pack(
            side=tk.LEFT, padx=5
        )
        ttk.Button(tools_frame.body, text="恢复默认", command=controller.reset_to_defaults).pack(
            side=tk.LEFT, padx=5
        )
