"""Qt event adapter for DWM rendering, mouse forwarding and region drawing."""

from __future__ import annotations

from PyQt5.QtCore import QPoint, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QCursor, QMouseEvent, QPainter
from PyQt5.QtWidgets import QLabel, QVBoxLayout, QWidget

from ..models import ThumbnailRegion, WindowHandle
from .region_drawing_controller import RegionDrawingController
from .thumbnail_mouse_forwarder import ThumbnailMouseForwarder
from .thumbnail_renderer import DwmThumbnailRenderer


class ThumbnailWidget(QWidget):
    """Compose thumbnail services while remaining the public Qt widget."""

    clone_clicked = pyqtSignal(tuple, int, bool)
    region_drawn = pyqtSignal(ThumbnailRegion)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._renderer = DwmThumbnailRenderer()
        self._drawing = RegionDrawingController()
        self._mouse_forwarder = ThumbnailMouseForwarder(self._renderer)

        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(40, 40)
        self.setMouseTracking(True)

        self._label = QLabel("右键点击选择要克隆的窗口", self)
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setStyleSheet("color: rgba(255,255,255,200); font-size: 11pt;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._label)

        self._repaint_timer = QTimer(self)
        self._repaint_timer.timeout.connect(self._on_repaint_timer)
        # 30 ms (~33 FPS) is overkill for an overlay that just draws a
        # rubber-band selection rectangle over a static DWM thumbnail.
        # 100 ms (~10 FPS) keeps it smooth to the eye at a fraction of
        # the repaint CPU. Trades nothing in memory, big drop in wakeups.
        self._repaint_timer.setInterval(100)

    @property
    def is_showing_thumbnail(self) -> bool:
        return self._renderer.is_valid

    @property
    def thumbnail_pixel_size(self) -> tuple:
        return self._renderer.pixel_size

    @property
    def thumbnail_original_size(self) -> tuple:
        return self._renderer.source_size

    @property
    def draw_mouse_regions(self) -> bool:
        return self._drawing.enabled

    @draw_mouse_regions.setter
    def draw_mouse_regions(self, value: bool):
        self._drawing.set_enabled(value)
        if value:
            self.setCursor(Qt.CrossCursor)
            self._repaint_timer.start()
            self.setFocus()
        else:
            self.setCursor(Qt.ArrowCursor)
            self._repaint_timer.stop()
        self._label.setVisible(not value)
        self._update_thumbnail()
        self._sync_border_frame_style()
        self.update()

    @property
    def requires_region_confirmation(self) -> bool:
        return self._drawing.require_confirmation

    @property
    def report_thumbnail_clicks(self) -> bool:
        return self._mouse_forwarder.enabled

    @report_thumbnail_clicks.setter
    def report_thumbnail_clicks(self, value: bool):
        self._mouse_forwarder.enabled = value

    @property
    def selected_region(self) -> ThumbnailRegion:
        return self._renderer.region

    @selected_region.setter
    def selected_region(self, value: ThumbnailRegion):
        self._renderer.set_region(value)
        self._refresh_rendering()

    @property
    def constrain_to_region(self) -> bool:
        return self._renderer.region_enabled

    @constrain_to_region.setter
    def constrain_to_region(self, value: bool):
        if self._renderer.region_enabled != value:
            self._renderer.region_enabled = value
            self._refresh_rendering()

    def set_thumbnail_handle(
        self,
        window_handle: WindowHandle,
        region: ThumbnailRegion = None,
    ):
        source_hwnd = window_handle.handle if window_handle else 0
        if not source_hwnd:
            self.unset_thumbnail()
            return
        top_window = self.window()
        if not top_window:
            raise RuntimeError("ThumbnailWidget 不在顶层窗口中")
        destination_hwnd = int(top_window.winId())
        if not destination_hwnd:
            raise RuntimeError("无法获取顶层窗口句柄")
        self._renderer.set_source(destination_hwnd, source_hwnd, region)
        self._label.hide()
        self._refresh_rendering()

    def unset_thumbnail(self):
        self._renderer.clear()
        self._label.show()
        self._sync_border_frame_style()
        self.update()

    def set_black_mode(self):
        self._renderer.clear()
        self._label.hide()
        self._sync_border_frame_style()
        self.update()

    def _refresh_rendering(self) -> None:
        self._update_thumbnail()
        self._sync_border_frame_style()
        self.update()

    def _update_thumbnail(self):
        try:
            self._renderer.update(self, drawing=self._drawing.enabled)
        except Exception:
            self.unset_thumbnail()

    def _sync_border_frame_style(self):
        border_frame = self.parent()
        if border_frame is None:
            return
        main_window = self.window()
        if main_window and not getattr(main_window, "is_chrome_visible", True):
            return
        highlighted = (
            self._drawing.enabled
            or (self._renderer.region_enabled and self._renderer.region is not None)
            or bool(main_window and getattr(main_window, "is_black_mode", False))
        )
        color = "#FFC800" if highlighted else "white"
        border_frame.setStyleSheet(
            f"QFrame {{ background-color: #000000; border: 2px solid {color}; }}"
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_thumbnail()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._drawing.enabled:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)
        self._drawing.paint(painter, self.width(), self.height())
        painter.end()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self._drawing.begin(event.pos()):
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)
        if not self._drawing.enabled and not self._mouse_forwarder.enabled:
            event.ignore()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self._drawing.drawing:
            completed = self._drawing.release()
            if completed is not None:
                self._emit_region(*completed)
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)
        if not self._drawing.enabled and not self._mouse_forwarder.enabled:
            event.ignore()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drawing.move(
            event.pos(),
            left_down=event.buttons() == Qt.LeftButton,
        ):
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)
        if not self._drawing.enabled and not self._mouse_forwarder.enabled:
            event.ignore()

    def keyPressEvent(self, event):
        if self._drawing.enabled and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            completed = self._drawing.confirm()
            if completed is not None:
                self._emit_region(*completed)
            self.draw_mouse_regions = False
            event.accept()
            return
        if self._drawing.enabled and event.key() == Qt.Key_Escape:
            self.draw_mouse_regions = False
            event.accept()
            return
        super().keyPressEvent(event)

    def leaveEvent(self, event):
        self._drawing.suspended = True
        self.update()
        super().leaveEvent(event)

    def enterEvent(self, event):
        self._drawing.suspended = False
        self.update()
        super().enterEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        payload = self._mouse_forwarder.double_click_payload(
            event.pos(), event.button()
        )
        if payload is not None:
            self.clone_clicked.emit(*payload)
        super().mouseDoubleClickEvent(event)

    def _client_to_thumbnail(self, pos: QPoint) -> tuple:
        """Compatibility delegate for existing callers and tests."""
        return self._renderer.client_to_source(pos)

    def _emit_region(self, start: QPoint, end: QPoint) -> None:
        region = self._drawing.make_region(start, end, self._renderer)
        if region is not None:
            self.region_drawn.emit(region)

    def _raise_region_drawn(self, start: QPoint, end: QPoint):
        """Compatibility delegate for existing callers."""
        self._emit_region(start, end)

    def _on_repaint_timer(self):
        if self._drawing.enabled:
            self.update()

    def enable_mouse_regions_drawing_with_mouse_down(self):
        if self._drawing.enabled:
            return
        self._drawing.require_confirmation = False
        self.draw_mouse_regions = True
        cursor_position = self.mapFromGlobal(QCursor.pos())
        event = QMouseEvent(
            QMouseEvent.MouseButtonPress,
            cursor_position,
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier,
        )
        self.mousePressEvent(event)

    def enable_mouse_regions_drawing_for_panel(self):
        if self._drawing.enabled:
            return
        self._drawing.require_confirmation = True
        self.draw_mouse_regions = True
        self.setFocus()
