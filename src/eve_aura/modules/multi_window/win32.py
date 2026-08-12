# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

IS_WINDOWS = os.name == "nt"


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class DWM_THUMBNAIL_PROPERTIES(ctypes.Structure):
    _fields_ = [("dwFlags", wintypes.DWORD), ("rcDestination", RECT),
                ("rcSource", RECT), ("opacity", ctypes.c_ubyte),
                ("fVisible", wintypes.BOOL), ("fSourceClientAreaOnly", wintypes.BOOL)]


@dataclass(frozen=True, slots=True)
class WindowInfo:
    hwnd: int
    pid: int
    title: str
    executable: str = ""


if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
    ]
    dwmapi.DwmRegisterThumbnail.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.POINTER(wintypes.HANDLE)]
    dwmapi.DwmUnregisterThumbnail.argtypes = [wintypes.HANDLE]
    dwmapi.DwmUpdateThumbnailProperties.argtypes = [wintypes.HANDLE, ctypes.POINTER(DWM_THUMBNAIL_PROPERTIES)]


def _require_windows() -> None:
    if not IS_WINDOWS:
        raise OSError("多开窗口模块只能在 Windows 上运行")


def window_title(hwnd: int) -> str:
    _require_windows()
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, len(buffer))
    return buffer.value


def window_pid(hwnd: int) -> int:
    _require_windows()
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def process_executable(pid: int) -> str:
    _require_windows()
    handle = kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return buffer.value
        return ""
    finally:
        kernel32.CloseHandle(handle)


def enumerate_windows(
    predicate: Callable[[WindowInfo], bool] | None = None,
    *,
    resolve_executables: bool = True,
) -> list[WindowInfo]:
    _require_windows()
    result: list[WindowInfo] = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def visit(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        title = window_title(hwnd)
        if not title:
            return True
        pid = window_pid(hwnd)
        executable = process_executable(pid) if resolve_executables else ""
        info = WindowInfo(int(hwnd), pid, title, executable)
        if predicate is None or predicate(info):
            result.append(info)
        return True

    callback = callback_type(visit)
    user32.EnumWindows(callback, 0)
    return result


def executable_name(info: WindowInfo) -> str:
    return executable_name_from_path(info.executable)


def executable_name_from_path(executable: str) -> str:
    return Path(executable).stem.casefold()


def get_foreground_window() -> int:
    _require_windows()
    return int(user32.GetForegroundWindow() or 0)


def activate_window(hwnd: int) -> None:
    _require_windows()
    if user32.IsIconic(hwnd):
        user32.ShowWindowAsync(hwnd, 9)
    if not user32.SetForegroundWindow(hwnd):
        user32.SwitchToThisWindow(hwnd, False)
    user32.SetFocus(hwnd)


def minimize_window(hwnd: int, animate: bool = True) -> None:
    _require_windows()
    if animate:
        user32.PostMessageW(hwnd, 0x0112, 0xF020, 0)
    else:
        user32.ShowWindowAsync(hwnd, 6)


class DwmThumbnail:
    def __init__(self, destination: int, source: int) -> None:
        _require_windows()
        self.handle = wintypes.HANDLE()
        self.properties = DWM_THUMBNAIL_PROPERTIES()
        self.properties.dwFlags = 0x1 | 0x4 | 0x8 | 0x10
        self.properties.opacity = 255
        self.properties.fVisible = True
        self.properties.fSourceClientAreaOnly = True
        if dwmapi.DwmRegisterThumbnail(destination, source, ctypes.byref(self.handle)) != 0:
            self.handle = wintypes.HANDLE()

    def update(self, left: int, top: int, right: int, bottom: int) -> None:
        if not self.handle:
            return
        self.properties.rcDestination = RECT(left, top, right, bottom)
        dwmapi.DwmUpdateThumbnailProperties(self.handle, ctypes.byref(self.properties))

    def close(self) -> None:
        if self.handle:
            dwmapi.DwmUnregisterThumbnail(self.handle)
            self.handle = wintypes.HANDLE()
