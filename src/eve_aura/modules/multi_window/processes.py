# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

from . import win32


class ProcessMonitor:
    PROCESS_NAME = "exefile"

    def __init__(self) -> None:
        self.cache: dict[int, win32.WindowInfo] = {}
        self._process_names: dict[int, str] = {}

    def _executable_name(self, info: win32.WindowInfo) -> str:
        cached = self._process_names.get(info.pid)
        if cached is not None:
            return cached
        executable = info.executable or win32.process_executable(info.pid)
        name = win32.executable_name_from_path(executable)
        self._process_names[info.pid] = name
        return name

    def scan(self) -> list[win32.WindowInfo]:
        windows = win32.enumerate_windows(resolve_executables=False)
        visible_pids = {item.pid for item in windows}
        self._process_names = {
            pid: name for pid, name in self._process_names.items() if pid in visible_pids
        }
        self.cache = {
            item.hwnd: item for item in windows
            if self._executable_name(item) == self.PROCESS_NAME
        }
        return list(self.cache.values())

    def all(self) -> list[win32.WindowInfo]:
        return list(self.cache.values())
