"""DWM thumbnail registration, layout and coordinate mapping."""

from __future__ import annotations

from PyQt5.QtCore import QPoint, QSize

from ..native.dwm import DwmThumbnail


class DwmThumbnailRenderer:
    DEFAULT_OPACITY = 255
    DRAWING_OPACITY = 130

    def __init__(self, thumbnail=None) -> None:
        self._thumbnail = thumbnail or DwmThumbnail()
        self.source_hwnd = 0
        self.source_size = (0, 0)
        self.region = None
        self.region_enabled = False
        self.thumbnail_size = QSize(0, 0)
        self.pad_width = 0
        self.pad_height = 0

    @property
    def is_valid(self) -> bool:
        return self._thumbnail.is_valid

    @property
    def pixel_size(self) -> tuple:
        if not self.is_valid:
            return (0, 0)
        if self.region_enabled and self.region is not None:
            return self.region.compute_region_size(self.source_size)
        return self.source_size

    def set_source(self, destination_hwnd: int, source_hwnd: int, region=None) -> None:
        self.clear()
        self.source_hwnd = source_hwnd
        self.region = region
        self.region_enabled = region is not None
        if not source_hwnd:
            return
        self._thumbnail.register(destination_hwnd, source_hwnd)
        self.source_size = self._thumbnail.get_source_size()

    def clear(self) -> None:
        if self._thumbnail.is_valid:
            self._thumbnail.unregister()
        self.source_hwnd = 0
        self.source_size = (0, 0)
        self.region = None
        self.region_enabled = False
        self.thumbnail_size = QSize(0, 0)
        self.pad_width = 0
        self.pad_height = 0

    def set_region(self, region) -> None:
        self.region = region
        self.region_enabled = region is not None

    def update(self, widget, *, drawing: bool) -> None:
        if not self.is_valid:
            return
        source_width, source_height = self.pixel_size
        if source_width <= 0 or source_height <= 0:
            return
        scale = min(widget.width() / source_width, widget.height() / source_height)
        width = int(source_width * scale)
        height = int(source_height * scale)
        self.thumbnail_size = QSize(width, height)
        self.pad_width = (widget.width() - width) // 2
        self.pad_height = (widget.height() - height) // 2

        top_window = widget.window()
        local = widget.mapTo(top_window, QPoint(self.pad_width, self.pad_height))
        destination = (local.x(), local.y(), width, height)
        if self.region_enabled and self.region is not None:
            source = self.region.compute_region_rectangle(self.source_size)
        else:
            source = (0, 0, self.source_size[0], self.source_size[1])
        opacity = self.DRAWING_OPACITY if drawing else self.DEFAULT_OPACITY
        self._thumbnail.update(
            destination,
            source,
            opacity=opacity,
            visible=True,
            source_client_area_only=True,
        )

    def client_to_source(self, pos: QPoint) -> tuple:
        width = self.thumbnail_size.width()
        height = self.thumbnail_size.height()
        if width <= 0 or height <= 0:
            return (0, 0)
        proportion_x = (pos.x() - self.pad_width) / width
        proportion_y = (pos.y() - self.pad_height) / height
        source_width, source_height = self.pixel_size
        offset = self.region.offset if self.region_enabled and self.region else (0, 0)
        return (
            int(proportion_x * source_width + offset[0]),
            int(proportion_y * source_height + offset[1]),
        )
