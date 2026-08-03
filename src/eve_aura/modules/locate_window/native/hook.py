"""
Windows Shell Hook API wrappers.

Used to intercept window creation/destruction events (HSHELL_*)
for features like group switch mode and window tracking.
"""

import ctypes
from ctypes import wintypes

_user32 = ctypes.windll.user32


def register_shell_hook_window(hwnd: int) -> bool:
    """
    Register a window to receive shell hook notifications.
    The window will receive WM_SHELLHOOK messages with HSHELL_* codes.
    """
    _RegisterShellHookWindow = _user32.RegisterShellHookWindow
    _RegisterShellHookWindow.argtypes = [wintypes.HWND]
    _RegisterShellHookWindow.restype = wintypes.BOOL
    return bool(_RegisterShellHookWindow(hwnd))


def deregister_shell_hook_window(hwnd: int) -> bool:
    """Unregister a shell hook window."""
    _DeregisterShellHookWindow = _user32.DeregisterShellHookWindow
    _DeregisterShellHookWindow.argtypes = [wintypes.HWND]
    _DeregisterShellHookWindow.restype = wintypes.BOOL
    return bool(_DeregisterShellHookWindow(hwnd))
