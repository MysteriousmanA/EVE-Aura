"""Local Alert module — wraps original GameAlertSystem as BaseModule.

GameAlertSystem has been modified to support embedded mode via parent=
parameter. All original functionality (monitoring, detection, alerts,
tray, overlays) is preserved.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Any, Mapping

from eve_aura.core.module_base import BaseModule, ModuleManifest
from eve_aura.core.events import Events

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


class LocalAlertModule(BaseModule):
    manifest = ModuleManifest(
        module_id="local_alert",
        module_name="本地预警",
        sort_order=1,
    )

    def __init__(self):
        super().__init__()
        self._alert_app = None

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        self.subscribe_event(Events.SETTINGS_CHANGED, self._on_settings_changed)
        self._view = self.create_view(shell.content)

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from .app import GameAlertSystem

        # Create GameAlertSystem in embedded mode.
        # setup_ui stores the wrapper frame as app._embedded_wrapper.
        self._alert_app = GameAlertSystem(
            parent=parent,
            audio_service=self.audio,
            screen_capture=self.screen_capture,
            process_pool=self.process_pool,
            ui_dispatcher=self.shell,
            shared_config_manager=self.config,
        )
        # Expose the shell event bus so alert triggers can notify other
        # modules (e.g. the music player to pause during alerts).
        self._alert_app.event_bus = self.shell.event_bus

        return getattr(self._alert_app, "_embedded_wrapper", parent)

    def on_app_ready(self, settings: Mapping[str, Any]) -> None:
        if not settings.get("auto_start_alert") or self._alert_app is None:
            return
        if not self._alert_app.is_monitoring:
            self.log.info("快速启动：自动开启预警监控")
            self.shell.root.after(500, self._alert_app.toggle_monitoring)

    def _on_settings_changed(self, settings: Mapping[str, Any]) -> None:
        if self._alert_app is None:
            return
        popup_enabled = bool(settings.get("alert_popup", True))
        self._alert_app.alert_popup_window_enabled = popup_enabled
        self._alert_app.alert_popup_window_var.set(popup_enabled)
        from .config.parameters import save_parameters_to_cache

        save_parameters_to_cache(self._alert_app)

    def on_app_closing(self) -> None:
        if self._alert_app:
            self._alert_app.request_shutdown()
