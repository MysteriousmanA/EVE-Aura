# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import os
import sys
import tkinter as tk
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from . import win32
from .config import ThumbnailConfiguration, load_legacy_profile
from .cycling import next_client
from .hotkeys import HotkeyService
from .processes import ProcessMonitor
from .thumbnails import ThumbnailManager

if TYPE_CHECKING:
    from eve_aura.services.config_manager import ConfigManager
    from .ui import MultiWindowView

NAMESPACE = "multi_window"
WINDOW_SCAN_INTERVAL_MS = 5000
ACTIVE_STATE_INTERVAL_MS = 100


class MultiWindowRuntime:
    def __init__(self, root: tk.Misc, config_manager: "ConfigManager", log) -> None:
        self.root, self.config_manager, self.log = root, config_manager, log
        self.config = self._load_config()
        self.monitor = ProcessMonitor()
        self.thumbnails: ThumbnailManager | None = None
        self.hotkeys: HotkeyService | None = None
        self.view: MultiWindowView | None = None
        self._scan_id: str | None = None
        self._active_state_id: str | None = None
        self._save_id: str | None = None
        self._running = False

    def attach_view(self, view: "MultiWindowView") -> None:
        self.view = view

    def _load_config(self) -> ThumbnailConfiguration:
        raw = self.config_manager.all(NAMESPACE)
        if raw:
            return ThumbnailConfiguration.from_dict(raw)
        executable_dir = Path(sys.executable if getattr(sys, "frozen", False) else sys.argv[0]).resolve().parent
        candidates = [executable_dir / "Profiles" / "Default" / "EVE-O Preview.json"]
        local_appdata = os.environ.get("LOCALAPPDATA")
        if local_appdata:
            candidates.append(Path(local_appdata) / "Eve-O Preview" / "Profiles" / "Default" / "EVE-O Preview.json")
        for candidate in candidates:
            imported = load_legacy_profile(candidate)
            if imported is not None:
                self.log.info("Imported EVE-O Preview profile from %s", candidate)
                self.config_manager.save(NAMESPACE, imported)
                return ThumbnailConfiguration.from_dict(imported)
        return ThumbnailConfiguration()

    def start(self) -> None:
        if self._running:
            return
        if os.name != "nt":
            self.log.warning("Multi-window previews are available only on Windows")
            return
        self._running = True
        self.thumbnails = ThumbnailManager(
            self.root, self.config, win32.activate_window, self._preview_geometry_changed
        )
        self._refresh_hotkeys()
        self._scan_id = self.root.after(1, self._scan_windows)
        self._active_state_id = self.root.after(1, self._refresh_active_state)

    def _scan_windows(self) -> None:
        self._scan_id = None
        if not self._running or not self.thumbnails:
            return
        try:
            windows = self.monitor.scan()
            self.thumbnails.synchronize(windows)
            if self.view:
                self.view.update_clients(sorted(item.title for item in windows))
        except Exception:
            self.log.exception("Failed to refresh EVE multi-window previews")
        if self._running:
            self._scan_id = self.root.after(WINDOW_SCAN_INTERVAL_MS, self._scan_windows)

    def _refresh_active_state(self) -> None:
        self._active_state_id = None
        if not self._running or not self.thumbnails:
            return
        try:
            self.thumbnails.update_active_state()
        except Exception:
            self.log.exception("Failed to refresh active EVE window state")
        if self._running:
            self._active_state_id = self.root.after(
                ACTIVE_STATE_INTERVAL_MS, self._refresh_active_state
            )

    def apply(self) -> None:
        if self.thumbnails:
            self.thumbnails.apply_configuration()
            self.thumbnails.update_visibility()
            self.thumbnails.update_active_state(force=True)
        self._refresh_hotkeys()
        self.save()

    def _refresh_hotkeys(self) -> None:
        bindings: list[tuple[str, Callable[[], None]]] = []
        for group in self.config.cycle_groups:
            bindings.extend((key, lambda g=group: self.cycle(g, False)) for key in group.forward_hotkeys)
            bindings.extend((key, lambda g=group: self.cycle(g, True)) for key in group.backward_hotkeys)
        bindings = [(key, callback) for key, callback in bindings if key.strip()]
        if not bindings:
            if self.hotkeys:
                self.hotkeys.stop()
                self.hotkeys = None
            return
        if self.hotkeys is None:
            self.hotkeys = HotkeyService(lambda callback: self.root.after(0, callback))
        failures = self.hotkeys.replace(bindings)
        if failures:
            self.log.warning("Unable to register multi-window hotkeys: %s", ", ".join(failures))

    def cycle(self, group: object, backwards: bool) -> None:
        windows = self.monitor.all()
        available = {item.title: item.hwnd for item in windows}
        foreground = win32.get_foreground_window()
        active = next((item.title for item in windows if item.hwnd == foreground), None)
        title = next_client(group, set(available), active, backwards)  # type: ignore[arg-type]
        if title:
            win32.activate_window(available[title])

    def _preview_geometry_changed(self, title: str, geometry: tuple[int, int, int, int]) -> None:
        size_changed = self.config.thumbnail_size != geometry[2:]
        self.config.thumbnail_size = geometry[2:]
        self.config.set_thumbnail_location(title, geometry[:2])
        if size_changed:
            if self.view:
                self.view.update_thumbnail_size(self.config.thumbnail_size)
            if self.thumbnails:
                self.thumbnails.apply_size(self.config.thumbnail_size, title)
        self._schedule_save()

    def _schedule_save(self) -> None:
        if self._save_id is not None:
            try:
                self.root.after_cancel(self._save_id)
            except Exception:
                pass
        self._save_id = self.root.after(500, self._save_scheduled)

    def _save_scheduled(self) -> None:
        self._save_id = None
        self.save()

    def save(self) -> None:
        if not self.config_manager.save(NAMESPACE, self.config.to_dict()):
            self.log.error("Failed to persist multi-window configuration")

    def stop(self) -> None:
        if not self._running and not self.thumbnails and not self.hotkeys:
            return
        self._running = False
        for timer_id in (self._scan_id, self._active_state_id, self._save_id):
            if timer_id is not None:
                try:
                    self.root.after_cancel(timer_id)
                except Exception:
                    pass
        self._scan_id = self._active_state_id = self._save_id = None
        self.save()
        if self.hotkeys:
            self.hotkeys.stop()
            self.hotkeys = None
        if self.thumbnails:
            self.thumbnails.close()
            self.thumbnails = None
