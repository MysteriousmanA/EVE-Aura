"""Windows native API wrappers for EVE-Aura locate_window."""

from .message import *
from .dwm import DwmThumbnail, is_composition_enabled, set_window_attribute, extend_frame_into_client_area
from .window import *
from .hook import register_shell_hook_window, deregister_shell_hook_window
from .hotkey import register_hot_key, unregister_hot_key, MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT
from .input import send_input, mouse_click, INPUT, INPUT_MOUSE, MOUSEINPUT, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP
