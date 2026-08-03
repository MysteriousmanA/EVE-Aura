"""
Windows window manipulation API wrappers (user32.dll).

Provides functions for:
- Window enumeration (EnumWindows, FindWindow)
- Window text and class retrieval
- Window style management
- Window positioning (SetWindowPos, MoveWindow)
- Window state changes (ShowWindow, SetForegroundWindow)
"""

import ctypes
from ctypes import wintypes

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32

# === Window enumerations ===

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def enum_windows(callback) -> bool:
    """
    Enumerate all top-level windows, calling callback(hwnd, lparam) for each.
    Callback should return True to continue enumeration, False to stop.
    """
    @WNDENUMPROC
    def _callback(hwnd, lparam):
        return callback(hwnd, lparam)
    return bool(_user32.EnumWindows(_callback, 0))


def find_window(class_name: str = None, window_name: str = None) -> int:
    """Find a top-level window by class name and/or window title."""
    hwnd = _user32.FindWindowW(
        class_name or None,
        window_name or None
    )
    return hwnd


def get_window(hwnd: int, relationship: int) -> int:
    """Get a window that has the specified relationship to the specified window."""
    return _user32.GetWindow(hwnd, relationship)


GW_HWNDFIRST = 0
GW_HWNDLAST = 1
GW_HWNDNEXT = 2
GW_HWNDPREV = 3
GW_OWNER = 4
GW_CHILD = 5
GW_ENABLEDPOPUP = 6


def get_window_text(hwnd: int) -> str:
    """Get the window title/text."""
    length = _user32.GetWindowTextLengthW(hwnd)
    if length == 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    _user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def get_window_class(hwnd: int) -> str:
    """Get the window class name."""
    buf = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def get_window_thread_process_id(hwnd: int):
    """Get the thread and process IDs that created the window."""
    pid = wintypes.DWORD(0)
    tid = _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return tid, pid.value


def is_window(hwnd: int) -> bool:
    """Check if a window handle is still valid."""
    return bool(_user32.IsWindow(hwnd))


def is_window_visible(hwnd: int) -> bool:
    """Check if the window is visible."""
    return bool(_user32.IsWindowVisible(hwnd))


def is_window_enabled(hwnd: int) -> bool:
    """Check if the window is enabled."""
    return bool(_user32.IsWindowEnabled(hwnd))


# === Window style ===

def get_window_long(hwnd: int, index: int) -> int:
    """Get window style/extended style information (32-bit compatible)."""
    # Use GetWindowLongPtrW for 64-bit compatibility
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        return _user32.GetWindowLongPtrW(hwnd, index)
    else:
        return _user32.GetWindowLongW(hwnd, index)


def set_window_long(hwnd: int, index: int, value: int) -> int:
    """Set window style/extended style information."""
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        return _user32.SetWindowLongPtrW(hwnd, index, value)
    else:
        return _user32.SetWindowLongW(hwnd, index, value)


# === Window positioning ===

def set_window_pos(hwnd: int, hwnd_insert_after: int,
                   x: int, y: int, cx: int, cy: int, flags: int) -> bool:
    """Change the size, position, and Z-order of a window."""
    return bool(_user32.SetWindowPos(hwnd, hwnd_insert_after, x, y, cx, cy, flags))


def move_window(hwnd: int, x: int, y: int, w: int, h: int, repaint: bool = True) -> bool:
    """Move and resize a window."""
    return bool(_user32.MoveWindow(hwnd, x, y, w, h, repaint))


def get_window_rect(hwnd: int):
    """Get the bounding rectangle of a window (screen coordinates)."""
    r = wintypes.RECT(0, 0, 0, 0)
    _user32.GetWindowRect(hwnd, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def get_client_rect(hwnd: int):
    """Get the client area rectangle of a window."""
    r = wintypes.RECT(0, 0, 0, 0)
    _user32.GetClientRect(hwnd, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def screen_to_client(hwnd: int, point) -> tuple:
    """Convert screen coordinates to client coordinates."""
    pt = wintypes.POINT(point[0], point[1])
    _user32.ScreenToClient(hwnd, ctypes.byref(pt))
    return (pt.x, pt.y)


def client_to_screen(hwnd: int, point) -> tuple:
    """Convert client coordinates to screen coordinates."""
    pt = wintypes.POINT(point[0], point[1])
    _user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return (pt.x, pt.y)


# === Window state ===

def show_window(hwnd: int, cmd: int) -> bool:
    """Set the specified window's show state."""
    return bool(_user32.ShowWindow(hwnd, cmd))


def set_foreground_window(hwnd: int) -> bool:
    """Bring the specified window to the foreground."""
    return bool(_user32.SetForegroundWindow(hwnd))


def set_active_window(hwnd: int) -> int:
    """Activate a window."""
    return _user32.SetActiveWindow(hwnd)


def bring_window_to_top(hwnd: int) -> bool:
    """Bring the window to the top of the Z-order."""
    return bool(_user32.BringWindowToTop(hwnd))


def get_foreground_window() -> int:
    """Get the handle of the foreground window."""
    return _user32.GetForegroundWindow()


# === Window icon ===

def get_class_long(hwnd: int, index: int) -> int:
    """Get class long value."""
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        return _user32.GetClassLongPtrW(hwnd, index)
    else:
        return _user32.GetClassLongW(hwnd, index)


GCL_ICON_SMALL = -14
GCL_ICON_BIG = -12
GCL_HICON = -14

# === Send message ===

def send_message(hwnd: int, msg: int, wparam: int = 0, lparam: int = 0) -> int:
    """Send a message to a window and wait for it to process it."""
    return _user32.SendMessageW(hwnd, msg, wparam, lparam)


def post_message(hwnd: int, msg: int, wparam: int = 0, lparam: int = 0) -> bool:
    """Post a message to a window's message queue."""
    return bool(_user32.PostMessageW(hwnd, msg, wparam, lparam))


def send_message_timeout(hwnd: int, msg: int, wparam: int = 0, lparam: int = 0,
                         flags: int = 0, timeout: int = 5000) -> int:
    """Send a message with a timeout."""
    result = ctypes.wintypes.DWORD(0)
    _user32.SendMessageTimeoutW(hwnd, msg, wparam, lparam, flags, timeout,
                                ctypes.byref(result))
    return result.value


SMTO_NORMAL = 0
SMTO_BLOCK = 1
SMTO_ABORTIFHUNG = 2
SMTO_NOTIMEOUTIFNOTHUNG = 8


# === Process / file ===

def get_window_module_filename(hwnd: int) -> str:
    """Get the executable path for a window's process."""
    pid = wintypes.DWORD(0)
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    hproc = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not hproc:
        return ""

    buf = ctypes.create_unicode_buffer(512)
    length = wintypes.DWORD(512)
    _kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(length))
    _kernel32.CloseHandle(hproc)

    return buf.value


# === Cursor ===

def get_cursor_pos():
    """Get the current cursor position in screen coordinates."""
    pt = wintypes.POINT(0, 0)
    _user32.GetCursorPos(ctypes.byref(pt))
    return (pt.x, pt.y)
