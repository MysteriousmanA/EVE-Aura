"""
黑窗尺寸/位置预设侧面板。

黑窗没有源窗口可裁剪，因此"区域选择"概念替换为"当前黑窗的
尺寸+位置预设"。预设列表独立于任何其它窗口列表，
存储在 settings 命名空间 ``saved_black_size_presets``。

- 保存：以当前窗口的 width/height/x/y 和用户输入的名称保存。
- 应用：双击或单选 → 加载预设到本窗口。
- 删除：移除已保存的预设。
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QInputDialog, QMessageBox,
    QGroupBox,
)
from PyQt5.QtCore import Qt

from ...settings_bridge import get_settings


class BlackSizePresetPanel(QWidget):
    """黑窗尺寸/位置预设管理与加载。"""

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self._main_window = main_window
        self._settings = get_settings()

        self.setWindowTitle("黑窗预设")
        self.setMinimumWidth(320)
        self.setWindowFlags(Qt.Dialog | Qt.WindowStaysOnTopHint)

        self._init_ui()
        self._refresh_list()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        info = QLabel(
            "保存当前黑窗尺寸和位置为预设。\n"
            "双击列表中的预设可立即应用到本窗口。"
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #555; font-size: 9pt;")
        layout.addWidget(info)

        # === 保存按钮 ===
        save_group = QGroupBox("保存")
        save_layout = QVBoxLayout(save_group)

        self._save_btn = QPushButton("💾 把当前黑窗保存为预设")
        self._save_btn.setMinimumHeight(40)
        self._save_btn.setStyleSheet(
            "QPushButton { font-weight: bold; font-size: 12pt; "
            "background-color: #0078D7; color: white; border-radius: 4px; padding: 6px; }"
            "QPushButton:hover { background-color: #1084E0; }"
            "QPushButton:pressed { background-color: #0068C0; }"
        )
        self._save_btn.clicked.connect(self._on_save)
        save_layout.addWidget(self._save_btn)
        layout.addWidget(save_group)

        # === 预设列表 ===
        list_group = QGroupBox("已保存的黑窗预设")
        list_layout = QVBoxLayout(list_group)

        self._preset_list = QListWidget()
        self._preset_list.itemDoubleClicked.connect(self._on_preset_selected)
        list_layout.addWidget(self._preset_list)

        btn_layout = QHBoxLayout()
        delete_btn = QPushButton("删除预设")
        delete_btn.clicked.connect(self._on_delete)
        btn_layout.addWidget(delete_btn)

        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self._refresh_list)
        btn_layout.addWidget(refresh_btn)
        list_layout.addLayout(btn_layout)

        layout.addWidget(list_group)

        # 关闭
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _on_save(self):
        name, ok = QInputDialog.getText(
            self, "保存黑窗预设", "请输入此预设的名称:"
        )
        if not ok or not name.strip():
            return
        name = name.strip()

        for p in self._settings.saved_black_size_presets:
            if p.get("name") == name:
                reply = QMessageBox.question(
                    self, "覆盖预设",
                    f"已存在同名预设 '{name}'，是否覆盖？",
                    QMessageBox.Yes | QMessageBox.No,
                )
                if reply != QMessageBox.Yes:
                    return
                break

        w = self._main_window.width()
        h = self._main_window.height()
        x = self._main_window.x()
        y = self._main_window.y()
        self._settings.add_black_size_preset(name, w, h, x, y)
        self._settings.save()
        self._refresh_list()

    def _on_preset_selected(self, item):
        name = item.text()
        for p in self._settings.saved_black_size_presets:
            if p.get("name") != name:
                continue
            self._apply_preset(p)
            return

    def _apply_preset(self, p: dict):
        self._main_window.setGeometry(
            int(p.get("x", self._main_window.x())),
            int(p.get("y", self._main_window.y())),
            int(p.get("width", self._main_window.width())),
            int(p.get("height", self._main_window.height())),
        )

    def _on_delete(self):
        item = self._preset_list.currentItem()
        if not item:
            return
        name = item.text()
        reply = QMessageBox.question(
            self, "删除预设",
            f"确定删除黑窗预设 '{name}'？",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self._settings.remove_black_size_preset(name)
            self._settings.save()
            self._refresh_list()

    def _refresh_list(self):
        self._preset_list.clear()
        for p in self._settings.saved_black_size_presets:
            label = (
                f"{p.get('name')}  ({p.get('width')}×{p.get('height')}"
                f" @ ({p.get('x')},{p.get('y')}))"
            )
            self._preset_list.addItem(QListWidgetItem(label))
