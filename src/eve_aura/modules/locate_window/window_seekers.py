"""
Window enumeration and search functionality.

Provides various strategies for finding and enumerating system windows
to use as thumbnail sources. Equivalent to the C# WindowSeekers/ namespace.
"""

import re
import ctypes
from ctypes import wintypes
from typing import List, Optional, Callable

from .models import WindowHandle
from .native import (
    enum_windows, get_window_text, get_window_class,
    get_window_long, get_window_thread_process_id,
    is_window_visible, is_window_enabled,
    GWL_STYLE, GWL_EXSTYLE,
    WS_VISIBLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE,
    WS_POPUP, WS_CHILD, WS_DISABLED,
    WS_CAPTION, WS_SYSMENU, WS_MINIMIZE,
)


class BaseWindowSeeker:
    """Base class for window seekers."""

    def __init__(self):
        self._windows: List[WindowHandle] = []
        self._owner_handle: int = 0
        self.skip_not_visible = True

    @property
    def windows(self) -> List[WindowHandle]:
        return self._windows

    @property
    def owner_handle(self) -> int:
        return self._owner_handle

    @owner_handle.setter
    def owner_handle(self, value: int):
        self._owner_handle = value

    def refresh(self):
        """Refresh the window list. Override in subclasses."""
        self._windows = self._find_windows()

    def _find_windows(self) -> List[WindowHandle]:
        """Find windows. Override in subclasses."""
        return []

    def _enumerate_and_filter(self, filter_fn: Callable[[int], bool] = None) -> List[WindowHandle]:
        """Enumerate all windows, applying standard filters and an optional custom filter."""
        result = []

        # Compile the title regex from settings (if configured)
        title_pattern = None
        try:
            from .settings_bridge import get_settings
            pattern_str = get_settings().window_title_regex
            if pattern_str and pattern_str.strip():
                title_pattern = re.compile(pattern_str)
        except Exception:
            pass

        def callback(hwnd, lparam):
            # Basic visibility filter
            if self.skip_not_visible and not is_window_visible(hwnd):
                return True

            # Skip our own windows
            if hwnd == self._owner_handle:
                return True

            # Standard "taskbar window" filters
            if not self._is_task_window(hwnd):
                return True

            # Title regex filter (if configured)
            if title_pattern is not None:
                title = get_window_text(hwnd)
                if not title or not title_pattern.search(title):
                    return True

            # Apply custom filter
            if filter_fn and not filter_fn(hwnd):
                return True

            try:
                wh = WindowHandle(hwnd)
                result.append(wh)
            except Exception:
                pass

            return True

        enum_windows(callback)
        return result

    @staticmethod
    def _is_task_window(hwnd: int) -> bool:
        """
        Check if a window should appear in the taskbar.
        Filters out invisible, disabled, tool windows, child windows, etc.
        """
        style = get_window_long(hwnd, GWL_STYLE)
        ex_style = get_window_long(hwnd, GWL_EXSTYLE)

        # Must be visible
        if not (style & WS_VISIBLE):
            return False

        # Skip disabled windows
        if style & WS_DISABLED:
            return False

        # Skip tool windows
        if ex_style & WS_EX_TOOLWINDOW:
            return False

        # Skip child windows
        if style & WS_CHILD:
            return False

        # Skip windows without caption (unless they have appwindow style)
        if not (style & WS_CAPTION):
            if not (ex_style & WS_EX_APPWINDOW):
                return False

        # Must have some title text
        title = get_window_text(hwnd)
        if not title or not title.strip():
            return False

        # Skip no-activate windows
        if ex_style & WS_EX_NOACTIVATE:
            return False

        return True


class TaskWindowSeeker(BaseWindowSeeker):
    """
    Finds all windows visible in the taskbar.
    Equivalent to C# TaskWindowSeeker.
    """

    def _find_windows(self) -> List[WindowHandle]:
        return self._enumerate_and_filter()


class ByTitleWindowSeeker(BaseWindowSeeker):
    """Finds windows matching a specific title."""

    def __init__(self, title: str = ""):
        super().__init__()
        self._search_title = title

    @property
    def search_title(self) -> str:
        return self._search_title

    @search_title.setter
    def search_title(self, value: str):
        self._search_title = value

    def _find_windows(self) -> List[WindowHandle]:
        search = self._search_title.lower()
        if not search:
            return []

        def filter_fn(hwnd):
            title = get_window_text(hwnd)
            return search in title.lower()

        return self._enumerate_and_filter(filter_fn)


class ByClassWindowSeeker(BaseWindowSeeker):
    """Finds windows matching a specific class name."""

    def __init__(self, class_name: str = ""):
        super().__init__()
        self._search_class = class_name

    @property
    def search_class(self) -> str:
        return self._search_class

    @search_class.setter
    def search_class(self, value: str):
        self._search_class = value

    def _find_windows(self) -> List[WindowHandle]:
        search = self._search_class.lower()
        if not search:
            return []

        def filter_fn(hwnd):
            cls = get_window_class(hwnd)
            return search in cls.lower()

        return self._enumerate_and_filter(filter_fn)


class PointBasedWindowSeeker(BaseWindowSeeker):
    """Finds the window under a specific screen point."""

    def __init__(self, point: tuple = (0, 0)):
        super().__init__()
        self._point = point

    @property
    def point(self) -> tuple:
        return self._point

    @point.setter
    def point(self, value: tuple):
        self._point = value

    def _find_windows(self) -> List[WindowHandle]:
        from .native import client_to_screen, get_window_rect
        x, y = self._point
        result = []

        def callback(hwnd, lparam):
            if not is_window_visible(hwnd) or not is_window_enabled(hwnd):
                return True
            if hwnd == self._owner_handle:
                return True

            rect = get_window_rect(hwnd)
            if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                try:
                    wh = WindowHandle(hwnd)
                    result.append(wh)
                except Exception:
                    pass

            return True

        enum_windows(callback)
        return result


class RestoreWindowSeeker(BaseWindowSeeker):
    """
    Attempts to find a previously cloned window based on stored settings.
    Used at startup to restore the last thumbnail.
    """

    def __init__(self):
        super().__init__()
        self._restore_hwnd: int = 0
        self._restore_title: str = ""
        self._restore_class: str = ""

    def configure(self, hwnd: int, title: str, class_name: str):
        """Set the parameters for restoration."""
        self._restore_hwnd = hwnd
        self._restore_title = title
        self._restore_class = class_name

    def _find_windows(self) -> List[WindowHandle]:
        results = []

        # Strategy 1: Try the exact HWND first
        if self._restore_hwnd:
            try:
                from .native import is_window
                if is_window(self._restore_hwnd):
                    wh = WindowHandle(self._restore_hwnd)
                    if wh.title:
                        return [wh]
            except Exception:
                pass

        # Strategy 2: Search by title
        if self._restore_title:
            def title_filter(hwnd):
                t = get_window_text(hwnd)
                return t == self._restore_title

            results = self._enumerate_and_filter(title_filter)
            if results:
                return results

        # Strategy 3: Search by class
        if self._restore_class:
            def class_filter(hwnd):
                c = get_window_class(hwnd)
                return c == self._restore_class

            results = self._enumerate_and_filter(class_filter)

        return results
