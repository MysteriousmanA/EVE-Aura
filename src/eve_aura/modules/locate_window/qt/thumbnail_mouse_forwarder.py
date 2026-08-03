"""Translate thumbnail mouse input into source-window click payloads."""

from __future__ import annotations


class ThumbnailMouseForwarder:
    def __init__(self, renderer) -> None:
        self._renderer = renderer
        self.enabled = False

    def double_click_payload(self, pos, button):
        if not self.enabled or not self._renderer.is_valid:
            return None
        return (self._renderer.client_to_source(pos), int(button), True)
