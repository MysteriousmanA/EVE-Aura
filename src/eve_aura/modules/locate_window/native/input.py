"""
Input simulation API wrappers.

Used for click forwarding: simulating mouse clicks and keyboard input
on the target (thumbnailed) window.
"""

import ctypes
from ctypes import wintypes

_user32 = ctypes.windll.user32

# Input types
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
INPUT_HARDWARE = 2

# Mouse event flags
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_ABSOLUTE = 0x8000

# Keyboard event flags
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("u", INPUT_UNION),
    ]


def send_input(*inputs: INPUT) -> int:
    """Synthesize keystrokes, mouse motions, and button clicks."""
    if not inputs:
        return 0
    array = (INPUT * len(inputs))(*inputs)
    return _user32.SendInput(len(array), array, ctypes.sizeof(INPUT))


def mouse_click(x: int, y: int, left: bool = True, double: bool = False):
    """
    Simulate a mouse click at the specified screen coordinates.

    Args:
        x, y: Screen coordinates.
        left: True for left click, False for right click.
        double: True for double-click.
    """
    # Move to position
    _user32.SetCursorPos(x, y)

    inputs = []
    flags_down = MOUSEEVENTF_LEFTDOWN if left else MOUSEEVENTF_RIGHTDOWN
    flags_up = MOUSEEVENTF_LEFTUP if left else MOUSEEVENTF_RIGHTUP

    inp_down = INPUT()
    inp_down.type = INPUT_MOUSE
    inp_down.mi.dwFlags = flags_down
    inputs.append(inp_down)

    if double:
        # Double click: down, up, down, up
        inp_up1 = INPUT()
        inp_up1.type = INPUT_MOUSE
        inp_up1.mi.dwFlags = flags_up
        inputs.append(inp_up1)

        inp_down2 = INPUT()
        inp_down2.type = INPUT_MOUSE
        inp_down2.mi.dwFlags = flags_down
        inputs.append(inp_down2)

    inp_up = INPUT()
    inp_up.type = INPUT_MOUSE
    inp_up.mi.dwFlags = flags_up
    inputs.append(inp_up)

    send_input(*inputs)
