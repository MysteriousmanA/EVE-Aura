"""Rat Helper module — wraps original RatHelperView as BaseModule.

RatHelperView already supports embedded mode via (parent, app_root, embedded=True).
"""

from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING, Any, Mapping

from eve_aura.core.module_base import BaseModule, ModuleManifest

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


class RatHelperModule(BaseModule):
    manifest = ModuleManifest(
        module_id="rat_helper",
        module_name="刷怪助手",
        sort_order=4,
    )

    def __init__(self):
        super().__init__()
        self._rat_view = None

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        self._view = self.create_view(shell.content)

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from eve_aura.ui.scrollable import ScrollableFrame
        from .app import RatHelperView
        scroll = ScrollableFrame(parent)
        self._rat_view = RatHelperView(
            scroll.body,
            self.shell.root,
            embedded=True,
            audio_service=self.audio,
            screen_capture=self.screen_capture,
            process_pool=self.process_pool,
            ui_dispatcher=self.shell,
            config_manager=self.config,
        )
        # Pack into the scrollable content area — ApplicationShell
        # switch_module() packs the ScrollableFrame itself.
        self._rat_view.frame.pack(fill="both", expand=True)
        return scroll

    def on_app_ready(self, settings: Mapping[str, Any]) -> None:
        if settings.get("auto_start_rat_helper") and self._rat_view is not None:
            self.log.info("快速启动：自动开启刷怪助手")
            self.shell.root.after(800, self._rat_view.start_all_regions)

    def on_app_closing(self) -> None:
        if self._rat_view:
            self._rat_view.shutdown()
        # Drain the shared monitoring thread pool once all regions have
        # stopped, so the daemon workers don't outlive the app.
        from .services.region_worker import shutdown_region_pool
        shutdown_region_pool(wait=True, timeout=5.0)
