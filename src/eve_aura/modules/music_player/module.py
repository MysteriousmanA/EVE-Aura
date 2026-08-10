# -*- coding: utf-8 -*-
"""Music Player module — embedded MP3 player styled UI."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from eve_aura.core.events import Events
from eve_aura.core.module_base import BaseModule, ModuleManifest

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


class MusicPlayerModule(BaseModule):
    manifest = ModuleManifest(
        module_id="music_player",
        module_name="音乐播放",
        sort_order=6,
    )

    def __init__(self) -> None:
        super().__init__()
        self._view = None
        self._player_view = None
        self._alert_resume_id = None

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        self._view = self.create_view(shell.content)
        # Yield to local alerts: pause music while the alert sounds,
        # then resume once the alert window ends.
        self.subscribe_event(
            Events.LOCAL_ALERT_TRIGGERED, self._on_local_alert_triggered
        )

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from eve_aura.ui.scrollable import ScrollableFrame
        from .ui.view import MusicPlayerView

        scroll = ScrollableFrame(parent)
        self._player_view = MusicPlayerView(
            scroll.body,
            audio_service=self.audio,
            log=self.log,
            config_manager=self.config,
        )
        self._player_view.frame.pack(fill=tk.BOTH, expand=True)
        return scroll

    def _on_local_alert_triggered(self, duration: float = 0.0) -> None:
        """Pause music for the duration of the alert.

        Invoked on the alert monitoring thread; route the actual UI
        work onto the Tk main loop, then schedule a restore once the
        alert window elapses.
        """
        root = self.shell.root
        root.after(0, self._do_alert_pause)
        # Cancel any previously scheduled resume (e.g. overlapping alerts).
        if self._alert_resume_id is not None:
            try:
                root.after_cancel(self._alert_resume_id)
            except Exception:
                pass
            self._alert_resume_id = None
        delay_ms = max(0, int(float(duration) * 1000))
        self._alert_resume_id = root.after(delay_ms, self._do_alert_resume)

    def _do_alert_pause(self) -> None:
        if self._player_view is not None:
            self._player_view.pause_for_alert()

    def _do_alert_resume(self) -> None:
        self._alert_resume_id = None
        if self._player_view is not None:
            self._player_view.resume_after_alert()

    def on_app_closing(self) -> None:
        if self._alert_resume_id is not None:
            try:
                self.shell.root.after_cancel(self._alert_resume_id)
            except Exception:
                pass
            self._alert_resume_id = None
        if self._player_view is not None:
            self._player_view.shutdown()