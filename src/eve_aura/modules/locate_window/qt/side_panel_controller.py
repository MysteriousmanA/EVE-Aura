"""Lifecycle owner for the optional Locate Window side panel."""

from __future__ import annotations

from PyQt5.QtCore import Qt


class SidePanelController:
    def __init__(self, owner) -> None:
        self._owner = owner
        self._panel = None

    @property
    def is_open(self) -> bool:
        return self._panel is not None

    def show(self, panel) -> None:
        self.close()
        self._panel = panel
        if panel is None:
            return
        panel.setParent(self._owner)
        panel.setWindowFlags(Qt.Dialog | Qt.WindowStaysOnTopHint)
        panel.show()

    def close(self) -> None:
        panel = self._panel
        self._panel = None
        if panel is not None:
            panel.close()
