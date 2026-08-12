# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING

from eve_aura.core.module_base import BaseModule, ModuleManifest

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell
    from .runtime import MultiWindowRuntime


class MultiWindowModule(BaseModule):
    manifest = ModuleManifest(
        module_id="multi_window",
        module_name="多开窗口",
        sort_order=4,
    )

    def __init__(self) -> None:
        super().__init__()
        self._runtime: MultiWindowRuntime | None = None

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        self._view = self.create_view(shell.content)

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from .runtime import MultiWindowRuntime
        from .ui import MultiWindowView

        self._runtime = MultiWindowRuntime(self.shell.root, self.config, self.log)
        view = MultiWindowView(parent, self._runtime.config, self._runtime.apply)
        self._runtime.attach_view(view)
        return view

    def on_app_ready(self, settings) -> None:
        del settings
        if self._runtime:
            self._runtime.start()

    def on_app_closing(self) -> None:
        if self._runtime:
            self._runtime.stop()
