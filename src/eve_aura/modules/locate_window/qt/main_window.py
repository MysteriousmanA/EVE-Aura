"""
OnTopReplica 主窗口。

无边框置顶窗口，承载缩略图控件，提供右键菜单和键盘快捷键。
Equivalent to the C# MainForm.
"""

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QMenu, QAction, QActionGroup,
    QApplication, QDesktopWidget, QSystemTrayIcon, QStyle, QFrame,
)
from PyQt5.QtCore import Qt, QPoint, QSize, QTimer, pyqtSignal, QEvent
from PyQt5.QtGui import QMouseEvent, QKeyEvent, QWheelEvent, QIcon, QCloseEvent, QCursor

from .thumbnail_widget import ThumbnailWidget
from ..models import WindowHandle, ThumbnailRegion, ScreenPosition
from ..settings_bridge import get_settings
from .fullscreen_manager import FullscreenManager
from .window_list_menu import WindowListMenuManager
from .black_resize_controller import (
    BlackResizeController,
    MIN_BLACK_HEIGHT,
    MIN_BLACK_WIDTH,
)
from .side_panel_controller import SidePanelController
class MainWindow(QMainWindow):
    """OnTopReplica 主窗口。"""

    window_activated = pyqtSignal()

    def __init__(self, startup_options=None,
                 use_hotkeys: bool = True):
        super().__init__()

        self._settings = get_settings()
        self._startup_options = startup_options
        self._use_hotkeys = use_hotkeys

        self._fullscreen_manager = FullscreenManager(self)

        self._window_list_manager = None

        self._is_chrome_visible = True
        self._aspect_ratio = 1.0
        self._keep_aspect_ratio = True
        self._current_thumbnail_handle: WindowHandle = None
        self._is_black_mode: bool = False

        self._drag_pos = None
        self.setMouseTracking(True)

        self._init_ui()
        self._black_resize = BlackResizeController(self, self._thumbnail_panel)
        self._side_panels = SidePanelController(self)
        self.setFocusPolicy(Qt.StrongFocus)
        self._thumbnail_panel.installEventFilter(self)

    def _init_ui(self):
        """初始化界面。"""
        self.setWindowTitle("OnTopReplica")
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        # 外层透明，内层 QFrame 用来画白色边框
        self._border_frame = QFrame(self)
        self._border_frame.setStyleSheet(
            "QFrame { background-color: #000000; border: 2px solid white; }"
        )
        self.setCentralWidget(self._border_frame)

        layout = QVBoxLayout(self._border_frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._thumbnail_panel = ThumbnailWidget(self._border_frame)
        self._thumbnail_panel.region_drawn.connect(self._on_quick_region_drawn)
        layout.addWidget(self._thumbnail_panel)

        self.resize(320, 240)
        screen = QDesktopWidget().availableGeometry(self)
        self.move(screen.left() + 40, screen.top() + 40)

    # === 属性 ===

    @property
    def thumbnail_panel(self):
        return self._thumbnail_panel

    @property
    def fullscreen_manager(self):
        return self._fullscreen_manager

    @property
    def current_thumbnail_window_handle(self):
        return self._current_thumbnail_handle

    @current_thumbnail_window_handle.setter
    def current_thumbnail_window_handle(self, value):
        self._current_thumbnail_handle = value

    @property
    def is_black_mode(self) -> bool:
        return self._is_black_mode

    # === 宽高比 ===

    @property
    def keep_aspect_ratio(self) -> bool:
        return self._keep_aspect_ratio

    @keep_aspect_ratio.setter
    def keep_aspect_ratio(self, value: bool):
        self._keep_aspect_ratio = value
        if value:
            self._refresh_aspect_ratio()

    @property
    def aspect_ratio(self) -> float:
        return self._aspect_ratio

    @aspect_ratio.setter
    def aspect_ratio(self, value: float):
        if value > 0.0:
            self._aspect_ratio = value

    def set_aspect_ratio_from_size(self, size: tuple, force_refresh: bool = True):
        w, h = size
        if h <= 0:
            return
        self._aspect_ratio = w / h
        self._keep_aspect_ratio = True
        if force_refresh:
            self._refresh_aspect_ratio()

    def _refresh_aspect_ratio(self):
        if not self._keep_aspect_ratio:
            return
        client_w = self._thumbnail_panel.width()
        client_h = int(client_w / self._aspect_ratio)
        screen = QDesktopWidget().availableGeometry(self)
        client_h = max(client_h, self.minimumSize().height())
        client_h = min(client_h, screen.height())
        if client_h != int(client_w / self._aspect_ratio):
            client_w = int(client_h * self._aspect_ratio)
        self.resize(client_w, client_h)

    def refresh_aspect_ratio(self):
        self._refresh_aspect_ratio()

    def fit_to_thumbnail(self, scale: float):
        try:
            sw, sh = self._thumbnail_panel.thumbnail_pixel_size
            self.resize(int(sw * scale), int(sh * scale))
        except Exception:
            pass

    # === 缩略图操作 ===

    def set_thumbnail(self, handle: WindowHandle, region: ThumbnailRegion = None):
        try:
            self._current_thumbnail_handle = handle
            self._thumbnail_panel.set_thumbnail_handle(handle, region)
            if not self._fullscreen_manager.is_fullscreen:
                self.set_aspect_ratio_from_size(
                    self._thumbnail_panel.thumbnail_pixel_size
                )
        except Exception:
            self._thumbnail_panel.unset_thumbnail()

    def unset_thumbnail(self):
        self._current_thumbnail_handle = None
        self._is_black_mode = False
        self._thumbnail_panel.unset_thumbnail()
        self._keep_aspect_ratio = False

    def set_black_thumbnail(self):
        """切换到全黑模式:清除源窗口,保留纯黑底,不显示占位提示。"""
        self._current_thumbnail_handle = None
        self._is_black_mode = True
        self._thumbnail_panel.set_black_mode()
        self._keep_aspect_ratio = False

    def apply_black_size_preset(self, preset: dict) -> None:
        """切换到黑窗模式并应用命名预设的尺寸/位置。"""
        self.set_black_thumbnail()
        try:
            x = int(preset.get("x", self.x()))
            y = int(preset.get("y", self.y()))
            w = int(preset.get("width", self.width()))
            h = int(preset.get("height", self.height()))
        except (TypeError, ValueError):
            return
        w = max(MIN_BLACK_WIDTH, w)
        h = max(MIN_BLACK_HEIGHT, h)
        screen = QDesktopWidget().availableGeometry(self)
        if x < screen.left():
            x = screen.left()
        if y < screen.top():
            y = screen.top()
        if x + w > screen.right():
            x = max(screen.left(), screen.right() - w)
        if y + h > screen.bottom():
            y = max(screen.top(), screen.bottom() - h)
        self.setGeometry(x, y, w, h)

    def set_thumbnail_group(self, handles: list):
        if not handles:
            return
        self.set_thumbnail(handles[0], None)

    # === 窗口边框 ===

    @property
    def is_chrome_visible(self) -> bool:
        return self._is_chrome_visible

    @is_chrome_visible.setter
    def is_chrome_visible(self, value: bool):
        if not value and not self._thumbnail_panel.is_showing_thumbnail:
            return
        self._is_chrome_visible = value
        if value:
            # 恢复边框：由 _sync_border_frame_style 根据区域状态决定颜色
            self._thumbnail_panel._sync_border_frame_style()
        else:
            self._border_frame.setStyleSheet(
                "QFrame { background-color: #000000; border: none; }"
            )
        self.show()
        self.update()

    # === 侧面板 ===

    @property
    def is_side_panel_open(self) -> bool:
        return self._side_panels.is_open

    def set_side_panel(self, panel):
        self._side_panels.show(panel)

    def close_side_panel(self):
        self._side_panels.close()

    # === 右键菜单 ===

    def open_context_menu(self, position=None):
        menu = QMenu(self)

        # 选择窗口
        windows_menu = menu.addMenu("选择窗口...")
        if self._window_list_manager:
            self._window_list_manager.populate_menu(windows_menu)

        menu.addSeparator()

        if self._is_black_mode:
            # 黑窗模式下:用"保存为预设"取代"选择区域",
            # 因为黑窗没有源窗口可裁剪
            preset_action = menu.addAction("保存为预设...")
            preset_action.triggered.connect(self._on_menu_black_preset)
            menu.addSeparator()
        else:
            # 选择区域
            region_action = menu.addAction("选择区域...")
            region_action.setEnabled(self._thumbnail_panel.is_showing_thumbnail)
            region_action.triggered.connect(self._on_menu_region)
            menu.addSeparator()

        # 透明度
        opacity_menu = menu.addMenu("透明度")
        for pct in [100, 80, 60, 40]:
            action = opacity_menu.addAction(f"{pct}%")
            action.setCheckable(True)
            if abs(self.windowOpacity() - pct / 100.0) < 0.01:
                action.setChecked(True)
            action.triggered.connect(lambda checked, p=pct: self.setWindowOpacity(p / 100.0))

        menu.addSeparator()

        # 显示窗口边框
        chrome_action = menu.addAction("显示窗口边框")
        chrome_action.setCheckable(True)
        chrome_action.setChecked(self._is_chrome_visible)
        chrome_action.setEnabled(self._thumbnail_panel.is_showing_thumbnail)
        chrome_action.triggered.connect(
            lambda: setattr(self, 'is_chrome_visible', not self._is_chrome_visible)
        )

        menu.addSeparator()

        # 设置
        menu.addAction("设置...", self._on_menu_settings)

        menu.addSeparator()

        # 退出
        menu.addAction("退出", self.close)

        if position:
            menu.exec_(position)
        else:
            menu.exec_(QCursor.pos())

    # === 菜单动作 ===

    def _on_menu_region(self):
        from .side_panels.region_panel import RegionPanel
        self.set_side_panel(RegionPanel(self))

    def _on_menu_settings(self):
        from .side_panels.options_panel import OptionsPanel
        self.set_side_panel(OptionsPanel(self))

    def _on_menu_black_preset(self):
        from .side_panels.black_size_preset_panel import BlackSizePresetPanel
        self.set_side_panel(BlackSizePresetPanel(self))

    def _on_quick_region_drawn(self, region: ThumbnailRegion):
        if self._thumbnail_panel.requires_region_confirmation:
            return
        self._thumbnail_panel.draw_mouse_regions = False
        self._thumbnail_panel.selected_region = region
        self.set_aspect_ratio_from_size(self._thumbnail_panel.thumbnail_pixel_size)
        self._fix_position_and_size()

    # === 键盘事件 ===

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_F11:
            self._fullscreen_manager.toggle()
            return

        if event.key() == Qt.Key_Escape:
            if self._fullscreen_manager.is_fullscreen:
                self._fullscreen_manager.switch_back()
            return

        if event.modifiers() == Qt.AltModifier:
            if event.key() in (Qt.Key_1, Qt.Key_Exclam):
                self.fit_to_thumbnail(0.25)
            elif event.key() in (Qt.Key_2, Qt.Key_At):
                self.fit_to_thumbnail(0.50)
            elif event.key() in (Qt.Key_3, Qt.Key_NumberSign, Qt.Key_0, Qt.Key_ParenRight):
                self.fit_to_thumbnail(1.0)
            elif event.key() in (Qt.Key_4, Qt.Key_Dollar):
                self.fit_to_thumbnail(2.0)
            elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self._fullscreen_manager.toggle()

        super().keyPressEvent(event)

    def wheelEvent(self, event: QWheelEvent):
        if not self._fullscreen_manager.is_fullscreen:
            if self._thumbnail_panel.is_showing_thumbnail:
                self.set_aspect_ratio_from_size(
                    self._thumbnail_panel.thumbnail_pixel_size, force_refresh=False
                )
            delta = event.angleDelta().y() // 6
            new_w = max(self.minimumWidth(), self.width() + delta)
            self.resize(new_w, int(new_w / self._aspect_ratio))
        event.accept()

    # === 鼠标事件（拖拽+双击+右键） ===

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if not self._thumbnail_panel.draw_mouse_regions:
            self._fullscreen_manager.toggle()
        super().mouseDoubleClickEvent(event)

    def _begin_black_resize_if_needed(self, event: QMouseEvent) -> bool:
        """黑窗模式下,根据事件坐标判断是否启动边缘 resize。返回 True 表示已处理。"""
        return self._black_resize.begin(event, black_mode=self._is_black_mode)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.RightButton:
            self.open_context_menu(event.globalPos())
            return
        if (event.button() == Qt.LeftButton and
                event.modifiers() == Qt.ControlModifier and
                self._thumbnail_panel.is_showing_thumbnail and
                not self._thumbnail_panel.draw_mouse_regions):
            self._thumbnail_panel.enable_mouse_regions_drawing_with_mouse_down()
            return
        if event.button() == Qt.LeftButton:
            if self._begin_black_resize_if_needed(event):
                event.accept()
                return
            self._drag_pos = event.globalPos()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._black_resize.active:
            self._black_resize.apply(event.globalPos())
            return
        if self._drag_pos is not None and event.buttons() == Qt.LeftButton:
            delta = event.globalPos() - self._drag_pos
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self._drag_pos = event.globalPos()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            if self._black_resize.finish():
                event.accept()
                return
            self._drag_pos = None
        super().mouseReleaseEvent(event)

    def _apply_black_resize(self, global_pos: QPoint) -> None:
        """根据方向和原始几何应用黑窗 resize。"""
        self._black_resize.apply(global_pos)

    def eventFilter(self, obj, event):
        """监控子控件的鼠标移动,以便黑窗模式下在边缘显示调整光标。"""
        if obj is self._thumbnail_panel and self._is_black_mode:
            if event.type() == QEvent.MouseMove and not self._black_resize.active:
                self._black_resize.update_hover_cursor(event.pos())
                return False
            if event.type() == QEvent.Leave:
                self._black_resize.clear_hover_cursor()
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)

    def closeEvent(self, event: QCloseEvent):
        self._settings.restore_last_show_chrome = self._is_chrome_visible
        self._settings.restore_last_position = (self.x(), self.y())
        self._settings.restore_last_size = (self.width(), self.height())

        if (self._thumbnail_panel.is_showing_thumbnail and
                self._current_thumbnail_handle is not None):
            self._settings.restore_last_window_title = self._current_thumbnail_handle.title
            self._settings.restore_last_window_hwnd = self._current_thumbnail_handle.handle
            self._settings.restore_last_window_class = self._current_thumbnail_handle.class_name
        else:
            self._settings.restore_last_window_title = ""
            self._settings.restore_last_window_hwnd = 0
            self._settings.restore_last_window_class = ""

        self._settings.save()
        self._thumbnail_panel.unset_thumbnail()

        # Deregister from the shared window registry
        from ..shared_services import ReplicaWindowRegistry
        ReplicaWindowRegistry().remove(self)

        event.accept()

    # === 公开辅助方法 ===

    def ensure_visible(self):
        self._fullscreen_manager.switch_back()
        self.show()
        self.activateWindow()
        self.raise_()

    def reset_main_form(self):
        self.unset_thumbnail()
        self.close_side_panel()
        screen = QDesktopWidget().availableGeometry(self)
        self.move(screen.left() + 40, screen.top() + 40)
        self.resize(320, 240)
        self.show()
        self.activateWindow()
        self.raise_()

    def _fix_position_and_size(self):
        screen = QDesktopWidget().availableGeometry(self)
        margin = 10
        if self.width() > screen.width():
            self.resize(screen.width() - margin, self.height())
        if self.height() > screen.height():
            self.resize(self.width(), screen.height() - margin)
        x, y = self.x(), self.y()
        if x + self.width() > screen.right():
            x = screen.right() - self.width() - margin
        if y + self.height() > screen.bottom():
            y = screen.bottom() - self.height() - margin
        self.move(max(screen.left(), x), max(screen.top(), y))
