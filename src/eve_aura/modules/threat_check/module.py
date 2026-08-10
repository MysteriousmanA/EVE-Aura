"""Threat Check module — query zKillboard danger ratio by character name."""

from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING

from eve_aura.core.module_base import BaseModule, ModuleManifest

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


class ThreatCheckModule(BaseModule):
    manifest = ModuleManifest(
        module_id="threat_check",
        module_name="威胁判断",
        sort_order=7,
    )

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        self._view = self.create_view(shell.content)

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from eve_aura.ui.scrollable import ScrollableFrame
        from .ui.view import ThreatCheckView

        scroll = ScrollableFrame(parent)
        view = ThreatCheckView(scroll.body, config_manager=self.config)
        view.frame.pack(fill="both", expand=True)
        return scroll
