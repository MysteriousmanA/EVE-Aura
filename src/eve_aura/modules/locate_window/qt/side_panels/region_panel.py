"""
区域选择侧面板。

提供：
- "框选区域" 按钮 → 进入交互式绘制模式
- 绘制完成后按 Enter 确认
- 手动坐标调整（绝对和相对模式）
- 保存/加载/删除区域预设
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QGroupBox, QSpinBox, QMessageBox,
    QListWidget, QListWidgetItem, QInputDialog,
)
from PyQt5.QtCore import Qt, pyqtSignal

from ...models import ThumbnailRegion, StoredRegion
from ...settings_bridge import get_settings


class RegionPanel(QWidget):
    """区域选择和管理侧面板。"""

    region_applied = pyqtSignal(ThumbnailRegion)

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self._main_window = main_window
        self._settings = get_settings()
        self._is_drawing = False

        self.setWindowTitle("选择区域")
        self.setMinimumWidth(320)
        self.setWindowFlags(Qt.Dialog | Qt.WindowStaysOnTopHint)

        self._init_ui()
        self._refresh_list()

        self._main_window.thumbnail_panel.region_drawn.connect(self._on_region_drawn)

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # === 顶部：框选按钮 ===
        draw_group = QGroupBox("交互式框选")
        draw_layout = QVBoxLayout(draw_group)

        self._draw_btn = QPushButton("🖱 在缩略图上框选区域")
        self._draw_btn.setMinimumHeight(40)
        self._draw_btn.setStyleSheet(
            "QPushButton { font-weight: bold; font-size: 12pt; "
            "background-color: #0078D7; color: white; border-radius: 4px; padding: 6px; }"
            "QPushButton:hover { background-color: #1084E0; }"
            "QPushButton:pressed { background-color: #0068C0; }"
        )
        self._draw_btn.clicked.connect(self._on_start_draw)
        draw_layout.addWidget(self._draw_btn)

        self._draw_hint = QLabel(
            "点击后：在缩略图上拖拽框选区域，"
            "完成后按 <b>Enter</b> 确认，或按 <b>Esc</b> 取消。"
        )
        self._draw_hint.setWordWrap(True)
        self._draw_hint.setStyleSheet("color: #666; font-size: 9pt;")
        self._draw_hint.setVisible(False)
        draw_layout.addWidget(self._draw_hint)

        layout.addWidget(draw_group)

        # === 区域模式选择 ===
        mode_group = QGroupBox("区域模式")
        mode_layout = QVBoxLayout(mode_group)

        self._mode_combo = QComboBox()
        self._mode_combo.addItem("绝对坐标（像素）", "absolute")
        self._mode_combo.addItem("相对坐标（距边框）", "relative")
        self._mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        mode_layout.addWidget(self._mode_combo)

        coords_layout = QHBoxLayout()
        self._x_label = QLabel("X:")
        coords_layout.addWidget(self._x_label)
        self._x_spin = QSpinBox()
        self._x_spin.setRange(0, 99999)
        coords_layout.addWidget(self._x_spin)

        self._y_label = QLabel("Y:")
        coords_layout.addWidget(self._y_label)
        self._y_spin = QSpinBox()
        self._y_spin.setRange(0, 99999)
        coords_layout.addWidget(self._y_spin)
        mode_layout.addLayout(coords_layout)

        coords2_layout = QHBoxLayout()
        self._w_label = QLabel("宽度:")
        coords2_layout.addWidget(self._w_label)
        self._w_spin = QSpinBox()
        self._w_spin.setRange(0, 99999)
        coords2_layout.addWidget(self._w_spin)

        self._h_label = QLabel("高度:")
        coords2_layout.addWidget(self._h_label)
        self._h_spin = QSpinBox()
        self._h_spin.setRange(0, 99999)
        coords2_layout.addWidget(self._h_spin)
        mode_layout.addLayout(coords2_layout)

        layout.addWidget(mode_group)

        # 应用按钮
        apply_btn = QPushButton("应用区域")
        apply_btn.clicked.connect(self._on_apply)
        layout.addWidget(apply_btn)

        # === 存储的预设 ===
        stored_group = QGroupBox("区域预设")
        stored_layout = QVBoxLayout(stored_group)

        self._region_list = QListWidget()
        self._region_list.itemDoubleClicked.connect(self._on_region_selected)
        stored_layout.addWidget(self._region_list)

        btn_layout = QHBoxLayout()

        save_btn = QPushButton("保存为预设")
        save_btn.clicked.connect(self._on_save)
        btn_layout.addWidget(save_btn)

        delete_btn = QPushButton("删除预设")
        delete_btn.clicked.connect(self._on_delete)
        btn_layout.addWidget(delete_btn)

        stored_layout.addLayout(btn_layout)
        layout.addWidget(stored_group)

        # 关闭
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _on_mode_changed(self, index):
        """根据绝对/相对模式更新标签。"""
        mode = self._mode_combo.currentData()
        if mode == "absolute":
            self._x_label.setText("X:")
            self._y_label.setText("Y:")
            self._w_label.setText("宽度:")
            self._h_label.setText("高度:")
        else:
            self._x_label.setText("左:")
            self._y_label.setText("上:")
            self._w_label.setText("右:")
            self._h_label.setText("下:")

    def _on_start_draw(self):
        """进入交互式框选模式。"""
        if not self._main_window.thumbnail_panel.is_showing_thumbnail:
            QMessageBox.warning(self, "无缩略图", "请先选择一个窗口进行克隆。")
            return

        self._is_drawing = True
        self._draw_btn.setEnabled(False)
        self._draw_btn.setText("⏳ 正在框选... 按 Enter 确认")
        self._draw_hint.setVisible(True)

        thumb = self._main_window.thumbnail_panel
        thumb.enable_mouse_regions_drawing_for_panel()

    def _on_region_drawn(self, region: ThumbnailRegion):
        """缩略图上完成区域框选后的回调。"""
        if not self._is_drawing:
            return

        self._is_drawing = False
        self._draw_btn.setEnabled(True)
        self._draw_btn.setText("🖱 在缩略图上框选区域")
        self._draw_hint.setVisible(False)

        thumb = self._main_window.thumbnail_panel
        thumb.draw_mouse_regions = False

        # 将框选结果填入数值框
        self._mode_combo.setCurrentIndex(
            self._mode_combo.findData("relative" if region.relative else "absolute")
        )
        self._x_spin.setValue(region.x)
        self._y_spin.setValue(region.y)
        self._w_spin.setValue(region.width)
        self._h_spin.setValue(region.height)

        # 应用区域
        thumb.selected_region = region
        self._main_window.set_aspect_ratio_from_size(thumb.thumbnail_pixel_size)
        self._main_window._fix_position_and_size()

        self.region_applied.emit(region)

    def _on_apply(self):
        """手动应用当前数值。"""
        mode = self._mode_combo.currentData()
        region = ThumbnailRegion(
            x=self._x_spin.value(),
            y=self._y_spin.value(),
            width=self._w_spin.value(),
            height=self._h_spin.value(),
            relative=(mode == "relative"),
        )
        thumb = self._main_window.thumbnail_panel
        thumb.selected_region = region
        self._main_window.set_aspect_ratio_from_size(thumb.thumbnail_pixel_size)
        self._main_window._fix_position_and_size()
        self.region_applied.emit(region)

    def _on_save(self):
        """保存当前区域为预设。"""
        current = self._main_window.thumbnail_panel.selected_region
        if not current:
            QMessageBox.warning(self, "无区域", "当前没有选中区域。请先框选或配置一个区域。")
            return

        name, ok = QInputDialog.getText(
            self, "保存预设", "请输入此区域预设的名称:"
        )
        if ok and name.strip():
            stored = StoredRegion(name=name.strip(), region=current)
            self._settings.add_saved_region(stored)
            self._settings.save()
            self._refresh_list()

    def _on_delete(self):
        """删除选中的预设。"""
        item = self._region_list.currentItem()
        if not item:
            return

        name = item.text()
        reply = QMessageBox.question(
            self, "删除预设",
            "确定删除预设 '{}'？".format(name),
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self._settings.remove_saved_region(name)
            self._settings.save()
            self._refresh_list()

    def _on_region_selected(self, item):
        """从列表加载预设。"""
        name = item.text()
        for region in self._settings.saved_regions:
            if region.name == name:
                r = region.region
                self._mode_combo.setCurrentIndex(
                    self._mode_combo.findData("relative" if r.relative else "absolute")
                )
                self._x_spin.setValue(r.x)
                self._y_spin.setValue(r.y)
                self._w_spin.setValue(r.width)
                self._h_spin.setValue(r.height)
                self._on_apply()
                break

    def _refresh_list(self):
        """刷新预设列表。"""
        self._region_list.clear()
        for region in self._settings.saved_regions:
            item = QListWidgetItem(region.name)
            self._region_list.addItem(item)
