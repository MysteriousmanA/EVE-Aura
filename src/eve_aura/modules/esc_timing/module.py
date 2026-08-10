"""ESC Timing module — wraps original EscTimingView as BaseModule."""

from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING

from eve_aura.core.module_base import BaseModule, ModuleManifest

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


class EscTimingModule(BaseModule):
    manifest = ModuleManifest(
        module_id="esc_timing",
        module_name="远征计时",
        sort_order=2,
    )

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        self._view = self.create_view(shell.content)

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from eve_aura.ui.scrollable import ScrollableFrame
        from .ui.view import EscTimingView
        scroll = ScrollableFrame(parent)
        view = EscTimingView(scroll.body, config_manager=self.config)
        view.frame.pack(fill="both", expand=True)
        return scroll
