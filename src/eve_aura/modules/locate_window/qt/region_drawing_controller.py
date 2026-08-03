"""State and rendering for thumbnail region selection."""

from __future__ import annotations

from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtGui import QColor, QPen

from ..models import ThumbnailRegion


class RegionDrawingController:
    MIN_REGION_SIZE = 1

    def __init__(self) -> None:
        self.enabled = False
        self.drawing = False
        self.suspended = False
        self.confirmed = False
        self.require_confirmation = False
        self.start = QPoint(0, 0)
        self.last = QPoint(0, 0)

    def set_enabled(self, value: bool) -> None:
        self.enabled = value
        self.drawing = False
        self.confirmed = False
        self.suspended = False

    def begin(self, pos: QPoint) -> bool:
        if not self.enabled:
            return False
        self.drawing = True
        self.confirmed = False
        self.suspended = False
        self.start = pos
        self.last = pos
        return True

    def release(self) -> tuple[QPoint, QPoint] | None:
        if not self.enabled or not self.drawing:
            return None
        self.drawing = False
        self.suspended = False
        if self.require_confirmation:
            self.confirmed = True
            return None
        self.confirmed = False
        return (self.start, self.last)

    def move(self, pos: QPoint, *, left_down: bool) -> bool:
        if self.drawing and left_down:
            self.last = pos
            return True
        if self.enabled and not self.drawing and not self.confirmed:
            self.last = pos
            return True
        return False

    def confirm(self) -> tuple[QPoint, QPoint] | None:
        if self.enabled and self.confirmed:
            return (self.start, self.last)
        return None

    def make_region(self, start, end, renderer) -> ThumbnailRegion | None:
        width = renderer.thumbnail_size.width()
        height = renderer.thumbnail_size.height()
        if width < 1 or height < 1:
            return None
        left = max(0, min(min(start.x(), end.x()), width))
        right = max(0, min(max(start.x(), end.x()), width))
        top = max(0, min(min(start.y(), end.y()), height))
        bottom = max(0, min(max(start.y(), end.y()), height))
        source_start = renderer.client_to_source(QPoint(left, top))
        source_end = renderer.client_to_source(QPoint(right, bottom))
        region_width = max(self.MIN_REGION_SIZE, source_end[0] - source_start[0])
        region_height = max(self.MIN_REGION_SIZE, source_end[1] - source_start[1])
        return ThumbnailRegion.from_rectangle(
            source_start[0], source_start[1], region_width, region_height
        )

    def paint(self, painter, width: int, height: int) -> None:
        if self.drawing or self.confirmed:
            left = min(self.start.x(), self.last.x())
            right = max(self.start.x(), self.last.x())
            top = min(self.start.y(), self.last.y())
            bottom = max(self.start.y(), self.last.y())
            painter.setPen(QPen(QColor(255, 200, 0), 2.0))
            painter.drawRect(left, top, right - left, bottom - top)
            if self.confirmed:
                painter.fillRect(
                    left, top, right - left, bottom - top, QColor(255, 200, 0, 35)
                )
                painter.setPen(QColor(255, 255, 255))
                font = painter.font()
                font.setPointSize(10)
                font.setBold(True)
                painter.setFont(font)
                text_y = bottom + 22 if bottom + 22 < height else top - 8
                painter.drawText(left, text_y, "按 Enter 确认 | 按 Esc 取消")
        elif not self.suspended:
            painter.setPen(QPen(QColor(255, 200, 0), 1.0))
            painter.drawLine(0, self.last.y(), width, self.last.y())
            painter.drawLine(self.last.x(), 0, self.last.x(), height)
