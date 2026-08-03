"""
设置侧面板。

提供可配置的应用设置，包括全屏模式和启动行为。
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QComboBox, QGroupBox, QFormLayout, QLineEdit,
)
from PyQt5.QtCore import Qt

from ...settings_bridge import get_settings


class OptionsPanel(QWidget):
    """应用设置侧面板。"""

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self._main_window = main_window
        self._settings = get_settings()

        self.setWindowTitle("设置")
        self.setMinimumWidth(320)
        self.setWindowFlags(Qt.Dialog | Qt.WindowStaysOnTopHint)

        self._init_ui()
        self._load_settings()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # 全屏模式
        fs_group = QGroupBox("全屏模式")
        fs_layout = QFormLayout(fs_group)
        self._fs_combo = QComboBox()
        self._fs_combo.addItem("标准（工作区域）", "standard")
        self._fs_combo.addItem("全屏（整个屏幕）", "fullscreen")
        self._fs_combo.addItem("所有屏幕", "all_screens")
        fs_layout.addRow("模式:", self._fs_combo)
        layout.addWidget(fs_group)

        # 窗口过滤
        filter_group = QGroupBox("窗口过滤")
        filter_layout = QFormLayout(filter_group)
        self._title_regex_edit = QLineEdit()
        self._title_regex_edit.setPlaceholderText("留空 = 不过滤；例如: EVE -")
        filter_layout.addRow("标题正则表达式:", self._title_regex_edit)
        layout.addWidget(filter_group)

        # 启动行为
        startup_group = QGroupBox("启动行为")
        startup_layout = QVBoxLayout(startup_group)

        self._restore_window_cb = QCheckBox("启动时恢复上次克隆的窗口")
        startup_layout.addWidget(self._restore_window_cb)

        self._restore_size_cb = QCheckBox("启动时恢复窗口大小和位置")
        startup_layout.addWidget(self._restore_size_cb)

        layout.addWidget(startup_group)

        # 按钮
        btn_layout = QHBoxLayout()

        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self._on_save)
        btn_layout.addWidget(save_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.close)
        btn_layout.addWidget(cancel_btn)

        layout.addLayout(btn_layout)

    def _load_settings(self):
        mode = self._fs_combo.findData(self._settings.get_fullscreen_mode())
        if mode >= 0:
            self._fs_combo.setCurrentIndex(mode)
        self._title_regex_edit.setText(self._settings.window_title_regex)
        self._restore_window_cb.setChecked(self._settings.restore_last_window)
        self._restore_size_cb.setChecked(self._settings.restore_size_and_position)

    def _on_save(self):
        self._settings.set_fullscreen_mode(self._fs_combo.currentData())
        self._settings.window_title_regex = self._title_regex_edit.text().strip()
        self._settings.restore_last_window = self._restore_window_cb.isChecked()
        self._settings.restore_size_and_position = self._restore_size_cb.isChecked()
        self._settings.save()
        self.close()
