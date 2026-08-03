"""
Data models for OnTopReplica.

Contains WindowHandle (represents a window to clone), ThumbnailRegion
(represents a sub-region of a cloned window), StoredRegion (a saved region),
and ScreenPosition (enum for window positioning).
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional

from .native import (
    get_window_text, get_window_class, get_class_long, send_message_timeout,
    GCL_HICON, WM_GETICON, SMTO_ABORTIFHUNG, SMTO_BLOCK,
)


class ScreenPosition(Enum):
    """Independent screen position values for window placement."""
    TOP_LEFT = "top_left"
    TOP_RIGHT = "top_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_RIGHT = "bottom_right"
    CENTER = "center"


class WindowHandle:
    """
    Represents a system window by its HWND (handle).

    Provides lazy-loaded access to the window's title, class name, and icon.
    Equivalent to the C# WindowHandle class.
    """

    def __init__(self, hwnd: int, title: str = None):
        self._handle = hwnd
        self._title = title
        self._class = None
        self._icon = None
        self._icon_fetched = False

    @property
    def handle(self) -> int:
        """The window handle (HWND)."""
        return self._handle

    @property
    def title(self) -> str:
        """The window title. Fetched lazily if not provided."""
        if self._title is None:
            self._title = get_window_text(self._handle) or ""
        return self._title

    @property
    def class_name(self) -> str:
        """The window class name. Fetched lazily."""
        if self._class is None:
            self._class = get_window_class(self._handle) or ""
        return self._class

    @property
    def icon(self):
        """
        The window's icon. Returns a QIcon-compatible handle or None.
        Due to Qt/GDI differences, returns raw HICON for later conversion.
        """
        if not self._icon_fetched:
            self._fetch_icon()
        return self._icon

    def _fetch_icon(self):
        """Fetch the window's icon via Windows API."""
        import ctypes
        from ctypes import wintypes

        # Try WM_GETICON (large icon first, then small)
        result = wintypes.DWORD(0)
        send_result = send_message_timeout(
            self._handle, WM_GETICON, 2, 0,
            SMTO_ABORTIFHUNG | SMTO_BLOCK, 500
        )
        if send_result:
            self._icon = send_result
            self._icon_fetched = True
            return

        # Try WM_GETICON small
        send_result = send_message_timeout(
            self._handle, WM_GETICON, 0, 0,
            SMTO_ABORTIFHUNG | SMTO_BLOCK, 500
        )
        if send_result:
            self._icon = send_result
            self._icon_fetched = True
            return

        # Try class small icon
        class_icon = get_class_long(self._handle, GCL_HICON)
        if class_icon:
            self._icon = class_icon

        self._icon_fetched = True

    def __repr__(self):
        return (f"WindowHandle(#{self._handle}, "
                f"title='{self.title}', class={self.class_name})")

    def __eq__(self, other):
        if not isinstance(other, WindowHandle):
            return False
        return self._handle == other._handle

    def __hash__(self):
        return hash(self._handle)


@dataclass
class ThumbnailRegion:
    """
    Represents a sub-region of a thumbnail source window.

    Can work in two modes:
    - **Absolute mode**: bounds expressed in absolute pixel values from (0,0).
    - **Relative mode**: bounds expressed as padding from window borders.
      In this mode:
        bounds.x = padding left
        bounds.y = padding top
        bounds.width = padding right
        bounds.height = padding bottom

    Equivalent to the C# ThumbnailRegion class.
    """

    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0
    relative: bool = False

    @classmethod
    def from_rectangle(cls, x: int, y: int, width: int, height: int):
        """Create an absolute-region ThumbnailRegion from a rectangle."""
        return cls(x=x, y=y, width=width, height=height, relative=False)

    @classmethod
    def from_padding(cls, left: int, top: int, right: int, bottom: int):
        """Create a relative-region ThumbnailRegion from padding values."""
        return cls(x=left, y=top, width=right, height=bottom, relative=True)

    @property
    def offset(self):
        """The (x, y) offset of the region from the top-left corner."""
        return (self.x, self.y)

    @property
    def padding(self):
        """Get bounds as (left, top, right, bottom) padding. Valid in relative mode only."""
        if not self.relative:
            raise ValueError("Cannot get padding in absolute mode")
        return (self.x, self.y, self.width, self.height)

    def compute_region_rectangle(self, source_size: tuple):
        """
        Compute the actual pixel rectangle of this region within a source
        thumbnail of the given size. Returns (x, y, width, height).
        """
        sw, sh = source_size
        if self.relative:
            x = self.x
            y = self.y
            w = sw - self.x - self.width
            h = sh - self.y - self.height
        else:
            x, y, w, h = self.x, self.y, self.width, self.height

        # Constrain to bounds
        if x + w > sw:
            w = sw - x
        if y + h > sh:
            h = sh - y

        return (max(0, x), max(0, y), max(0, w), max(0, h))

    def compute_region_size(self, source_size: tuple):
        """
        Compute the effective pixel size of this region within a source thumbnail.
        Returns (width, height).
        """
        _, _, w, h = self.compute_region_rectangle(source_size)
        return (w, h)

    def switch_to_relative(self, source_size: tuple):
        """Convert from absolute to relative mode using the given source size."""
        if self.relative:
            return
        sw, sh = source_size
        self.x = self.x
        self.y = self.y
        self.width = sw - (self.x + self.width)
        self.height = sh - (self.y + self.height)
        self.relative = True

    def switch_to_absolute(self, source_size: tuple):
        """Convert from relative to absolute mode using the given source size."""
        if not self.relative:
            return
        sw, sh = source_size
        self.width = (sw - self.width) - self.x
        self.height = (sh - self.height) - self.y
        self.relative = False

    def to_dict(self) -> dict:
        """Serialize to dictionary for JSON storage."""
        return {
            'x': self.x, 'y': self.y,
            'width': self.width, 'height': self.height,
            'relative': self.relative,
        }

    @classmethod
    def from_dict(cls, d: dict) -> 'ThumbnailRegion':
        """Deserialize from dictionary."""
        return cls(
            x=d.get('x', 0), y=d.get('y', 0),
            width=d.get('width', 0), height=d.get('height', 0),
            relative=d.get('relative', False),
        )

    def __eq__(self, other):
        if not isinstance(other, ThumbnailRegion):
            return NotImplemented
        return (self.x == other.x and self.y == other.y
                and self.width == other.width and self.height == other.height
                and self.relative == other.relative)

    def __hash__(self):
        return hash((self.x, self.y, self.width, self.height, self.relative))

    def __repr__(self):
        mode = "relative" if self.relative else "absolute"
        return f"ThumbnailRegion(x={self.x}, y={self.y}, w={self.width}, h={self.height}, {mode})"


@dataclass
class StoredRegion:
    """A saved/named thumbnail region. Equivalent to the C# StoredRegion class."""

    name: str
    region: ThumbnailRegion

    def to_dict(self) -> dict:
        return {
            'name': self.name,
            'region': self.region.to_dict(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> 'StoredRegion':
        return cls(
            name=d['name'],
            region=ThumbnailRegion.from_dict(d['region']),
        )

    def __repr__(self):
        return f"StoredRegion({self.name})"
