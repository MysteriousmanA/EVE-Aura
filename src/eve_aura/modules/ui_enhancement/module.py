"""UI Enhancement module — wraps original UIEnhancementView as BaseModule."""

from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING

from eve_aura.core.module_base import BaseModule, ModuleManifest

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


class UIEnhancementModule(BaseModule):
    manifest = ModuleManifest(
        module_id="ui_enhancement",
        module_name="UI美化",
        sort_order=3,
    )

    def __init__(self) -> None:
        super().__init__()
        self._ui_view = None

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        self._view = self.create_view(shell.content)

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from eve_aura.ui.scrollable import ScrollableFrame
        from .ui.view import UIEnhancementView
        scroll = ScrollableFrame(parent)
        self._ui_view = UIEnhancementView(
            scroll.body,
            self.shell.root,
            self.screen_capture,
            self.config,
        )
        self._ui_view.root.pack(fill="both", expand=True)
        return scroll

    def on_app_closing(self) -> None:
        if self._ui_view is not None:
            self._ui_view.shutdown()
