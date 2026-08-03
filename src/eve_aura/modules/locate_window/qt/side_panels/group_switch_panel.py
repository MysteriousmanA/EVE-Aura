"""
窗口组切换侧面板。

允许用户选择多个窗口，当它们激活时自动切换缩略图。
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QAbstractItemView, QMessageBox,
)
from PyQt5.QtCore import Qt

from ...window_seekers import TaskWindowSeeker
from ...models import WindowHandle


class GroupSwitchPanel(QWidget):
    """配置组切换模式的面板。"""

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self._main_window = main_window

        self.setWindowTitle("组切换模式")
        self.setMinimumWidth(350)
        self.setWindowFlags(Qt.Dialog | Qt.WindowStaysOnTopHint)

        self._init_ui()
        self._refresh_windows()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        label = QLabel(
            "选择要加入组的窗口。\n"
            "当这些窗口被激活时，OnTopReplica 会自动切换缩略图。"
        )
        label.setWordWrap(True)
        layout.addWidget(label)

        self._window_list = QListWidget()
        self._window_list.setSelectionMode(QAbstractItemView.MultiSelection)
        layout.addWidget(self._window_list)

        btn_layout = QHBoxLayout()

        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self._refresh_windows)
        btn_layout.addWidget(refresh_btn)

        apply_btn = QPushButton("启动组模式")
        apply_btn.clicked.connect(self._on_apply)
        btn_layout.addWidget(apply_btn)

        layout.addLayout(btn_layout)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _refresh_windows(self):
        self._window_list.clear()
        seeker = TaskWindowSeeker()
        seeker.owner_handle = int(self._main_window.winId())
        seeker.refresh()

        for handle in seeker.windows:
            item = QListWidgetItem(handle.title)
            item.setData(Qt.UserRole, handle)
            self._window_list.addItem(item)

    def _on_apply(self):
        selected = []
        for item in self._window_list.selectedItems():
            handle = item.data(Qt.UserRole)
            if handle:
                selected.append(handle)

        if len(selected) < 2:
            QMessageBox.warning(
                self, "组模式",
                "请至少选择 2 个窗口用于组切换模式。"
            )
            return

        self._main_window.set_thumbnail_group(selected)
        QMessageBox.information(
            self, "组模式已启动",
            "组切换模式已激活。\n"
            "缩略图将在选定的窗口之间自动切换。"
        )
        self.close()
