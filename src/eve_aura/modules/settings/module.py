"""Settings module and explicit controller for global application options."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from eve_aura.core.module_base import BaseModule, ModuleManifest
from eve_aura.core.events import Events

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


class SettingsController:
    """Owns global settings state, persistence, and view callbacks."""

    DEFAULTS = {
        "minimize_to_tray": False,
        "alert_popup": True,
        "auto_start_alert": False,
        "auto_start_rat_helper": False,
        "auto_place_window": False,
    }

    def __init__(self, root, config_manager, event_bus, log):
        self._config_manager = config_manager
        self._event_bus = event_bus
        self._log = log

        # BooleanVars that SettingsView binds to
        self.minimize_to_tray_enabled = tk.BooleanVar(root, value=False)
        self.alert_popup_window_var = tk.BooleanVar(root, value=True)

        # 快速启动选项
        self.auto_start_alert = tk.BooleanVar(root, value=False)
        self.auto_start_rat_helper = tk.BooleanVar(root, value=False)
        self.auto_place_window = tk.BooleanVar(root, value=False)

        # Widget refs set by SettingsView
        self.tray_checkbox = None
        self.alert_popup_checkbox = None

    def log_message(self, msg: str) -> None:
        self._log.info(msg)

    def on_tray_setting_change(self) -> None:
        self.save_settings()
        self._log.info("托盘设置已更新")

    def on_alert_popup_change(self) -> None:
        self.save_settings()

    def _current_settings(self) -> dict:
        return {
            "minimize_to_tray": bool(self.minimize_to_tray_enabled.get()),
            "alert_popup": bool(self.alert_popup_window_var.get()),
            "auto_start_alert": bool(self.auto_start_alert.get()),
            "auto_start_rat_helper": bool(self.auto_start_rat_helper.get()),
            "auto_place_window": bool(self.auto_place_window.get()),
        }

    def _apply_settings(self, data: dict) -> None:
        values = {**self.DEFAULTS, **data}
        self.minimize_to_tray_enabled.set(bool(values["minimize_to_tray"]))
        self.alert_popup_window_var.set(bool(values["alert_popup"]))
        self.auto_start_alert.set(bool(values["auto_start_alert"]))
        self.auto_start_rat_helper.set(bool(values["auto_start_rat_helper"]))
        self.auto_place_window.set(bool(values["auto_place_window"]))

    def save_settings(self) -> None:
        settings = self._current_settings()
        self._config_manager.save("settings", settings)
        self._event_bus.publish(Events.SETTINGS_CHANGED, settings=settings)

    def load_settings(self) -> None:
        data = self._config_manager.all("settings")
        self._apply_settings(data)

    def clear_settings_cache(self) -> None:
        if not messagebox.askyesno("确认", "确定要清除软件设置缓存吗？"):
            return
        self._config_manager.clear("settings")
        self._apply_settings({})
        self._event_bus.publish(
            Events.SETTINGS_CHANGED,
            settings=self._current_settings(),
        )
        self.log_message("软件设置缓存已清除")
        messagebox.showinfo("成功", "软件设置缓存已清除")

    def reset_to_defaults(self) -> None:
        if not messagebox.askyesno("确认", "确定要恢复软件设置默认值吗？"):
            return
        self._apply_settings({})
        self.save_settings()
        self.log_message("软件设置已恢复默认值")
        messagebox.showinfo("成功", "软件设置已恢复默认值")


class SettingsModule(BaseModule):
    manifest = ModuleManifest(
        module_id="settings",
        module_name="软件设置",
        sort_order=0,
    )

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        self._settings_controller = SettingsController(
            shell.root,
            self.config,
            self.bus,
            self.log,
        )
        self._settings_controller.load_settings()
        self._view = self.create_view(shell.content)

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from eve_aura.ui.scrollable import ScrollableFrame
        from .ui.view import SettingsView

        scroll = ScrollableFrame(parent)
        view = SettingsView(
            scroll.body, self._settings_controller, config_manager=self.config
        )
        view.frame.pack(fill=tk.BOTH, expand=True)
        return scroll
