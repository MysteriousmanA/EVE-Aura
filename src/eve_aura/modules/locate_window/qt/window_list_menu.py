"""
窗口列表菜单管理器。

动态填充可用窗口列表，供用户选择要克隆的窗口。
Equivalent to the C# WindowListMenuManager class.
"""

from typing import List, Optional
from PyQt5.QtWidgets import QMenu, QAction
from PyQt5.QtGui import QIcon

from ..models import WindowHandle, StoredRegion, ThumbnailRegion
from ..settings_bridge import get_settings


MAX_WINDOW_TITLE_LENGTH = 55


class WindowListMenuManager:
    """管理窗口选择菜单的动态填充。

    窗口列表从共享的 ``WindowCacheService`` 中读取（后台线程定时刷新），
    而不是在菜单打开时同步调用 EnumWindows，避免阻塞 GUI 线程。
    """

    def __init__(self, main_window, parent_menu: QMenu = None):
        self._main_window = main_window
        self._parent_menu = parent_menu
        self._cache_service = None

    def set_cache_service(self, cache_service) -> None:
        """绑定共享的窗口缓存服务。

        由模块在构造后调用，避免构造函数的循环依赖。
        """
        self._cache_service = cache_service

    def populate_menu(self, menu: QMenu, current_selection: WindowHandle = None):
        """用可用窗口列表填充菜单（从缓存读取，不阻塞 GUI）。"""
        menu.clear()

        settings = get_settings()
        regions = settings.saved_regions

        # "无" 选项
        none_action = menu.addAction("无")
        none_action.setData(None)
        none_action.setCheckable(True)
        is_black_mode = (
            getattr(self._main_window, 'is_black_mode', False)
        )
        none_action.setChecked(current_selection is None and not is_black_mode)
        none_action.triggered.connect(
            lambda: self._main_window.unset_thumbnail()
        )

        menu.addSeparator()

        # 从共享缓存读取窗口列表（O(1) 快照）
        windows = self._cache_service.get_windows() if self._cache_service else []

        # 添加每个窗口
        for handle in windows:
            title = handle.title
            if len(title) > MAX_WINDOW_TITLE_LENGTH:
                title = title[:MAX_WINDOW_TITLE_LENGTH] + "..."

            if regions:
                # 有存储区域 → 创建子菜单
                submenu = QMenu(title, menu)
                whole_action = submenu.addAction("完整窗口")
                whole_action.setData(handle)
                whole_action.triggered.connect(
                    lambda checked, h=handle: self._main_window.set_thumbnail(h, None)
                )
                submenu.addSeparator()

                for region in regions:
                    region_action = submenu.addAction(region.name)
                    region_action.setData((handle, region.region))
                    region_action.triggered.connect(
                        lambda checked, h=handle, r=region: self._main_window.set_thumbnail(h, r.region)
                    )

                menu.addMenu(submenu)
            else:
                action = menu.addAction(title)
                action.setData(handle)
                action.setCheckable(True)
                action.setChecked(handle == current_selection)
                action.triggered.connect(
                    lambda checked, h=handle: self._main_window.set_thumbnail(h, None)
                )

        # "全黑" 选项：放在所有窗口之后
        if windows:
            menu.addSeparator()
        black_action = menu.addAction("全黑")
        black_action.setData("__black__")
        black_action.setCheckable(True)
        black_action.setChecked(is_black_mode)
        black_action.triggered.connect(
            lambda: self._main_window.set_black_thumbnail()
        )

        # "全黑" 子菜单：列出已保存的黑窗尺寸预设,
        # 选中后切换到黑窗模式并应用预设尺寸
        black_submenu = menu.addMenu("黑窗预设")
        presets = settings.saved_black_size_presets
        if not presets:
            empty_action = black_submenu.addAction("（无已保存预设）")
            empty_action.setEnabled(False)
        else:
            for preset in presets:
                label = "{name}  ({w}×{h})".format(
                    name=preset.get("name", "未命名"),
                    w=preset.get("width", 0),
                    h=preset.get("height", 0),
                )
                action = black_submenu.addAction(label)
                action.triggered.connect(
                    lambda checked, p=dict(preset):
                        self._main_window.apply_black_size_preset(p)
                )

    def refresh(self):
        """请求后台缓存立即刷新（用于强制更新窗口列表）。"""
        if self._cache_service:
            self._cache_service.invalidate()
