# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import ctypes
import os
import queue
import re
import threading
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 1, 2, 4, 8, 0x4000
_NAMED_KEYS = {
    "BACK": 0x08, "BACKSPACE": 0x08, "TAB": 0x09, "ENTER": 0x0D,
    "RETURN": 0x0D, "ESC": 0x1B, "ESCAPE": 0x1B, "SPACE": 0x20,
    "PAGEUP": 0x21, "PAGEDOWN": 0x22, "END": 0x23, "HOME": 0x24,
    "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28,
    "INSERT": 0x2D, "DELETE": 0x2E, "NUMLOCK": 0x90, "SCROLL": 0x91,
}


@dataclass(frozen=True, slots=True)
class ParsedHotkey:
    modifiers: int
    key: int


def parse_hotkey(value: str) -> ParsedHotkey | None:
    parts = [p.strip().upper() for p in re.split(r"\s*\+\s*|\s*,\s*", value) if p.strip()]
    modifiers, key = MOD_NOREPEAT, None
    for part in parts:
        if part in {"CTRL", "CONTROL", "CONTROLKEY"}:
            modifiers |= MOD_CONTROL
        elif part in {"ALT", "MENU"}:
            modifiers |= MOD_ALT
        elif part in {"SHIFT", "SHIFTKEY"}:
            modifiers |= MOD_SHIFT
        elif part in {"WIN", "WINDOWS", "LWIN", "RWIN"}:
            modifiers |= MOD_WIN
        elif re.fullmatch(r"F(?:[1-9]|1[0-9]|2[0-4])", part):
            key = 0x70 + int(part[1:]) - 1
        elif len(part) == 1 and part.isalnum():
            key = ord(part)
        elif part in _NAMED_KEYS:
            key = _NAMED_KEYS[part]
        else:
            return None
    return ParsedHotkey(modifiers, key) if key is not None else None


class HotkeyService:
    def __init__(self, dispatch: Callable[[Callable[[], None]], None]) -> None:
        self.dispatch = dispatch
        self._commands: queue.Queue[tuple[list[tuple[str, Callable[[], None]]], queue.Queue[list[str]]]] = queue.Queue()
        self._callbacks: dict[int, Callable[[], None]] = {}
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()

    def start(self) -> None:
        if os.name != "nt" or self._thread:
            return
        self._ready.clear()
        self._thread = threading.Thread(target=self._loop, name="Aura multi-window hotkeys", daemon=True)
        self._thread.start()
        self._ready.wait(2)

    def replace(self, bindings: list[tuple[str, Callable[[], None]]]) -> list[str]:
        self.start()
        if not self._thread:
            return [value for value, _ in bindings]
        response: queue.Queue[list[str]] = queue.Queue(maxsize=1)
        self._commands.put((bindings, response))
        ctypes.windll.user32.PostThreadMessageW(self._thread.native_id, 0x8001, 0, 0)
        try:
            return response.get(timeout=2)
        except queue.Empty:
            return [value for value, _ in bindings]

    def stop(self) -> None:
        thread = self._thread
        if thread:
            ctypes.windll.user32.PostThreadMessageW(thread.native_id, 0x0012, 0, 0)
            thread.join(timeout=2)
            self._thread = None

    def _loop(self) -> None:
        user32, msg = ctypes.windll.user32, wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        self._ready.set()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312 and int(msg.wParam) in self._callbacks:
                self.dispatch(self._callbacks[int(msg.wParam)])
            elif msg.message == 0x8001:
                self._replace_on_thread(user32)
        for hotkey_id in self._callbacks:
            user32.UnregisterHotKey(None, hotkey_id)
        self._callbacks.clear()

    def _replace_on_thread(self, user32: object) -> None:
        while True:
            try:
                bindings, response = self._commands.get_nowait()
            except queue.Empty:
                return
            for hotkey_id in self._callbacks:
                user32.UnregisterHotKey(None, hotkey_id)
            self._callbacks.clear()
            failures = []
            for hotkey_id, (text, callback) in enumerate(bindings, 1):
                parsed = parse_hotkey(text)
                if not parsed or not user32.RegisterHotKey(None, hotkey_id, parsed.modifiers, parsed.key):
                    failures.append(text)
                else:
                    self._callbacks[hotkey_id] = callback
            response.put(failures)
