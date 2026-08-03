"""Black-window edge hit testing and constrained resize behavior."""

from __future__ import annotations

from PyQt5.QtCore import QPoint, QRect, Qt
from PyQt5.QtWidgets import QDesktopWidget


RESIZE_BORDER = 8
MIN_BLACK_WIDTH = 40
MIN_BLACK_HEIGHT = 40


def hit_test_edge(rect: QRect, pos: QPoint, border: int = RESIZE_BORDER) -> str:
    left = pos.x() <= rect.left() + border
    right = pos.x() >= rect.right() - border
    top = pos.y() <= rect.top() + border
    bottom = pos.y() >= rect.bottom() - border
    if top and left:
        return "nw"
    if top and right:
        return "ne"
    if bottom and left:
        return "sw"
    if bottom and right:
        return "se"
    if top:
        return "n"
    if bottom:
        return "s"
    if left:
        return "w"
    if right:
        return "e"
    return ""


def edge_cursor(direction: str) -> Qt.CursorShape:
    return {
        "n": Qt.SizeVerCursor,
        "s": Qt.SizeVerCursor,
        "e": Qt.SizeHorCursor,
        "w": Qt.SizeHorCursor,
        "ne": Qt.SizeBDiagCursor,
        "sw": Qt.SizeBDiagCursor,
        "nw": Qt.SizeFDiagCursor,
        "se": Qt.SizeFDiagCursor,
    }.get(direction, Qt.ArrowCursor)


class BlackResizeController:
    """Own transient resize state while MainWindow remains the event target."""

    def __init__(self, window, thumbnail_panel, *, screen_geometry=None) -> None:
        self._window = window
        self._panel = thumbnail_panel
        self._screen_geometry = screen_geometry or (
            lambda owner: QDesktopWidget().availableGeometry(owner)
        )
        self._direction = ""
        self._origin_rect = QRect()
        self._origin_global = QPoint()

    @property
    def active(self) -> bool:
        return bool(self._direction)

    def begin(self, event, *, black_mode: bool) -> bool:
        if event.button() != Qt.LeftButton or not black_mode:
            return False
        local_pos = self._panel.mapFromGlobal(event.globalPos())
        panel_rect = self._panel.rect()
        if not panel_rect.contains(local_pos):
            return False
        direction = hit_test_edge(panel_rect, local_pos)
        if not direction:
            return False
        self._direction = direction
        self._origin_rect = QRect(self._window.geometry())
        self._origin_global = event.globalPos()
        self._window.setCursor(edge_cursor(direction))
        return True

    def apply(self, global_pos: QPoint) -> None:
        if not self._direction:
            return
        origin = self._origin_rect
        dx = global_pos.x() - self._origin_global.x()
        dy = global_pos.y() - self._origin_global.y()
        x, y = origin.x(), origin.y()
        width, height = origin.width(), origin.height()

        if "w" in self._direction:
            x = origin.x() + dx
            width = origin.width() - dx
        if "e" in self._direction:
            width = origin.width() + dx
        if "n" in self._direction:
            y = origin.y() + dy
            height = origin.height() - dy
        if "s" in self._direction:
            height = origin.height() + dy

        if width < MIN_BLACK_WIDTH:
            if "w" in self._direction:
                x = origin.x() + origin.width() - MIN_BLACK_WIDTH
            width = MIN_BLACK_WIDTH
        if height < MIN_BLACK_HEIGHT:
            if "n" in self._direction:
                y = origin.y() + origin.height() - MIN_BLACK_HEIGHT
            height = MIN_BLACK_HEIGHT

        screen = self._screen_geometry(self._window)
        if x < screen.left():
            if "w" in self._direction:
                width -= screen.left() - x
            x = screen.left()
        if y < screen.top():
            if "n" in self._direction:
                height -= screen.top() - y
            y = screen.top()
        width = min(width, screen.width())
        height = min(height, screen.height())
        if x + width > screen.right():
            x = screen.right() - width
        if y + height > screen.bottom():
            y = screen.bottom() - height
        self._window.setGeometry(x, y, width, height)

    def finish(self) -> bool:
        if not self._direction:
            return False
        self._direction = ""
        self._window.unsetCursor()
        return True

    def update_hover_cursor(self, local_pos: QPoint) -> None:
        if self.active:
            return
        panel_rect = self._panel.rect()
        if panel_rect.contains(local_pos):
            self._window.setCursor(edge_cursor(hit_test_edge(panel_rect, local_pos)))
        else:
            self._window.unsetCursor()

    def clear_hover_cursor(self) -> None:
        if not self.active:
            self._window.unsetCursor()
