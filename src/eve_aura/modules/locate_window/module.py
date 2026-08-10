"""Locate Window module: lifecycle and embedded Tk control panel."""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Any, Mapping, Optional

from eve_aura.core.module_base import BaseModule, ModuleManifest

from .preset_controller import PresetController
from .qt.runtime_host import QtRuntimeHost
from .replica_window_factory import ReplicaWindowFactory

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell
    from .preset_manager import Preset


class LocateWindowModule(BaseModule):
    manifest = ModuleManifest(
        module_id="locate_window",
        module_name="小窗放置",
        sort_order=5,
    )

    def __init__(self) -> None:
        super().__init__()
        self._qt_runtime: Optional[QtRuntimeHost] = None
        self._preset_controller: Optional[PresetController] = None
        self._window_factory: Optional[ReplicaWindowFactory] = None
        self._status_var: Optional[tk.StringVar] = None

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        from .settings_bridge import _init

        _init(shell)
        self._qt_runtime = QtRuntimeHost(shell.root, self.log)
        self._window_factory = ReplicaWindowFactory(self._qt_runtime)
        self._preset_controller = PresetController(
            shell.root,
            self._window_factory,
            self.log,
            self._set_status,
        )
        self._view = self.create_view(shell.content)
        self._qt_runtime.ensure_initialized()

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from eve_aura.ui.scrollable import ScrollableFrame
        scroll = ScrollableFrame(parent)
        frame = ttk.Frame(scroll.body)
        ttk.Label(
            frame,
            text="小窗放置",
            font=("Microsoft YaHei UI", 16),
        ).pack(pady=(20, 10))
        ttk.Label(
            frame,
            text=(
                "选择一个窗口，在可拖拽的置顶小窗中实时预览其内容。\n"
                "基于 Windows DWM 缩略图 API。"
            ),
            font=("Microsoft YaHei UI", 9),
            justify="center",
        ).pack(pady=(0, 10))

        ttk.Button(
            frame,
            text="启动置顶小窗",
            command=self._launch_replica_window,
        ).pack(pady=10)
        self._status_var = tk.StringVar(value="就绪")
        ttk.Label(
            frame,
            textvariable=self._status_var,
            font=("Microsoft YaHei UI", 9),
        ).pack()
        ttk.Button(
            frame,
            text="检查 DWM 兼容性",
            command=self._check_platform_ui,
        ).pack(pady=5)
        ttk.Button(
            frame,
            text="关闭所有小窗",
            command=self._close_all_windows,
        ).pack(pady=5)
        ttk.Separator(frame, orient="horizontal").pack(fill="x", padx=10, pady=(10, 5))
        ttk.Button(
            frame,
            text="窗口美化",
            command=self._beautify_windows,
        ).pack(pady=5)
        ttk.Button(
            frame,
            text="保存至预设",
            command=self._save_preset,
        ).pack(pady=5)
        ttk.Button(
            frame,
            text="恢复预设",
            command=self._restore_preset,
        ).pack(pady=5)
        frame.pack(fill=tk.BOTH, expand=True)
        return scroll

    def on_deactivate(self) -> None:
        """Keep replica windows visible when navigating between modules."""

    def on_app_ready(self, settings: Mapping[str, Any]) -> None:
        if self._preset_controller is not None:
            self._preset_controller.schedule_auto_restore(settings)

    def on_app_closing(self) -> None:
        if self._qt_runtime is not None:
            self._qt_runtime.shutdown()

    def _set_status(self, message: str) -> None:
        if self._status_var is not None:
            self._status_var.set(message)

    def _launch_replica_window(self) -> None:
        """Create and register one independent always-on-top replica window."""
        if self._window_factory is None:
            return
        try:
            window_index = self._window_factory.active_count
            self._window_factory.create(use_hotkeys=(window_index == 0))
            count = self._window_factory.active_count

            self._set_status(
                f"小窗已启动（{count} 个）— 右键点击选择要克隆的窗口"
            )
            self.log.info(
                "Replica window #%d launched (total: %d)",
                window_index + 1,
                count,
            )
        except Exception as exc:
            self.log.error("Failed to launch replica window: %s", exc)
            self._set_status(f"启动失败：{exc}")

    def _close_all_windows(self) -> None:
        from .shared_services import ReplicaWindowRegistry

        registry = ReplicaWindowRegistry()
        count = registry.count
        registry.close_all()
        self._set_status(f"已关闭 {count} 个小窗" if count else "没有打开的小窗")
        self.log.info("Closed %d replica windows", count)

    def _beautify_windows(self) -> None:
        """Normalize sizes within region groups and align nearby rows."""
        from .settings_bridge import get_settings
        from .shared_services import ReplicaWindowRegistry

        windows = ReplicaWindowRegistry().windows
        if len(windows) < 2:
            self._set_status("至少需要 2 个小窗才能美化")
            return
        saved_regions = get_settings().saved_regions

        def region_name(window) -> str:
            try:
                region = window.thumbnail_panel.selected_region
                if region is not None:
                    match = next(
                        (item.name for item in saved_regions if item.region == region),
                        None,
                    )
                    if match:
                        return match
                    return f"(自定义 {region.x},{region.y},{region.width}x{region.height})"
            except Exception:
                pass
            return "(无区域)"

        groups: dict[str, list] = {}
        for window in windows:
            groups.setdefault(region_name(window), []).append(window)

        resized = 0
        aligned = 0
        for group in groups.values():
            if len(group) < 2:
                continue
            average_width = max(40, sum(item.width() for item in group) // len(group))
            average_height = max(40, sum(item.height() for item in group) // len(group))
            for window in group:
                window.resize(average_width, average_height)
            resized += len(group)

            tolerance = max(30, average_height // 2)
            for cluster in self._cluster_by_y(group, tolerance):
                if len(cluster) < 2:
                    continue
                median_y = sorted(item.y() for item in cluster)[len(cluster) // 2]
                for window in cluster:
                    if window.y() != median_y:
                        window.move(window.x(), median_y)
                        aligned += 1

        parts = [f"{resized} 个窗口已统一尺寸"]
        if aligned:
            parts.append(f"{aligned} 个已对齐")
        self._set_status("窗口美化完成：" + "，".join(parts))
        self.log.info(
            "Beautify: %d resized, %d aligned across %d group(s)",
            resized,
            aligned,
            len(groups),
        )

    @staticmethod
    def _cluster_by_y(windows: list, tolerance: int) -> list[list]:
        if not windows:
            return []
        sorted_windows = sorted(windows, key=lambda window: window.y())
        clusters = [[sorted_windows[0]]]
        for window in sorted_windows[1:]:
            if window.y() - clusters[-1][-1].y() <= tolerance:
                clusters[-1].append(window)
            else:
                clusters.append([window])
        return clusters

    def _save_preset(self) -> None:
        if self._preset_controller is not None:
            self._preset_controller.save_current()

    def _restore_preset(self) -> None:
        if self._preset_controller is not None:
            self._preset_controller.restore_selected()

    def _apply_preset(self, preset: "Preset") -> None:
        """Compatibility delegate for callers that already hold a Preset."""
        if self._preset_controller is not None:
            self._preset_controller.apply_preset(preset)

    def _check_platform_ui(self) -> None:
        try:
            from .native.dwm import is_composition_enabled

            if sys.platform != "win32":
                self._set_status("错误：需要 Windows 操作系统")
            elif not is_composition_enabled():
                self._set_status("错误：DWM 桌面合成（Aero）未启用")
            else:
                self._set_status("DWM 兼容，可以正常使用")
        except Exception as exc:
            self._set_status(f"检查失败：{exc}")
