"""
Global hotkey registration API wrappers.

Allows OnTopReplica to register global keyboard shortcuts
that work even when the application is not in focus.
"""

import ctypes
from ctypes import wintypes

_user32 = ctypes.windll.user32

# Modifier keys
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000


def register_hot_key(hwnd: int, hotkey_id: int, modifiers: int, vk: int) -> bool:
    """
    Register a global hotkey.

    Args:
        hwnd: Window handle to receive WM_HOTKEY messages.
        hotkey_id: Unique ID for this hotkey (0x0000 - 0xBFFF).
        modifiers: Combination of MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN.
        vk: Virtual key code.

    Returns:
        True if successful, False otherwise.
    """
    _RegisterHotKey = _user32.RegisterHotKey
    _RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    _RegisterHotKey.restype = wintypes.BOOL
    return bool(_RegisterHotKey(hwnd, hotkey_id, modifiers, vk))


def unregister_hot_key(hwnd: int, hotkey_id: int) -> bool:
    """Unregister a previously registered global hotkey."""
    _UnregisterHotKey = _user32.UnregisterHotKey
    _UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    _UnregisterHotKey.restype = wintypes.BOOL
    return bool(_UnregisterHotKey(hwnd, hotkey_id))
