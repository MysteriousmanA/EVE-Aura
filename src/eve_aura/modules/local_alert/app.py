# -*- coding: utf-8 -*-
import warnings
warnings.filterwarnings("ignore", category=UserWarning, message="pkg_resources is deprecated")

import tkinter as tk
import threading
import os
import sys
import ctypes

from .config import manager as config_manager
from .config.paths import get_cache_dir
from .services.alerts import trigger_alert
from .services.control import force_quit, toggle_monitoring, toggle_reverse_monitoring
from .ui.display import update_display
from .ui.logging import log_message
from .ui.selectors import set_capture_region
from .ui.setup import setup_ui
from .ui.tray import (
    minimize_to_tray,
    quit_application,
    show_window,
    start_monitoring_from_tray,
    stop_monitoring_from_tray,
)
from .ui.window import toggle_topmost
from eve_aura.utils.safe import safe_call


class GameAlertSystem:
    """主应用程序类。"""

    def _configure_windows_app_id(self):
        if os.name != "nt":
            return
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "EVEAura.LocalAlert"
            )
        except Exception as e:
            print(f"[DEBUG] 设置 AppUserModelID 失败: {e}")

    def _resolve_asset_path(self, filename):
        candidates = []

        # PyInstaller onefile: 临时解包目录
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, "assets", filename))

        # PyInstaller onedir / 运行目录
        if getattr(sys, "frozen", False):
            exe_dir = os.path.dirname(sys.executable)
            candidates.append(os.path.join(exe_dir, "assets", filename))
            candidates.append(os.path.join(self.current_directory, "assets", filename))
            candidates.append(os.path.join(os.path.dirname(exe_dir), "assets", filename))
            candidates.append(os.path.join(os.path.dirname(self.current_directory), "assets", filename))

        # 源码运行
        candidates.append(
            os.path.normpath(
                os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    "..",
                    "..",
                    "assets",
                    filename,
                )
            )
        )

        seen = set()
        for path in candidates:
            normalized = os.path.normpath(path)
            if normalized in seen:
                continue
            seen.add(normalized)
            if os.path.exists(normalized):
                return normalized
        return None

    def _apply_window_icon(self):
        icon_path = self._resolve_asset_path("taskbar_icon.png")
        if not icon_path:
            print("[DEBUG] 未找到任务栏图标 taskbar_icon.png")
            return

        try:
            self.window_icon = tk.PhotoImage(file=icon_path)
            self.root.iconphoto(True, self.window_icon)
            print(f"[DEBUG] 已加载任务栏图标: {icon_path}")
        except Exception as e:
            print(f"[DEBUG] 加载任务栏图标失败: {e}")

    def __init__(
        self,
        parent=None,
        audio_service=None,
        screen_capture=None,
        process_pool=None,
        ui_dispatcher=None,
        shared_config_manager=None,
    ):
        # Embedded mode: use parent frame instead of creating own Tk root
        self._embedded = parent is not None
        self.config_manager = shared_config_manager
        if audio_service is None:
            from eve_aura.services.audio import AudioService
            audio_service = AudioService()
            self._owns_audio_service = True
        else:
            self._owns_audio_service = False
        self.audio_service = audio_service
        if screen_capture is None:
            from eve_aura.services.screen_capture import ScreenCapture
            screen_capture = ScreenCapture()
            self._owns_screen_capture = True
        else:
            self._owns_screen_capture = False
        self.screen_capture = screen_capture
        self.process_pool = process_pool
        self.ui_dispatcher = ui_dispatcher

        # 1. 设置程序工作目录
        if getattr(sys, "frozen", False):
            self.current_directory = os.path.dirname(sys.executable)
        elif __file__:
            self.current_directory = os.path.dirname(os.path.abspath(__file__))
        else:
            self.current_directory = os.getcwd()

        if not self._embedded:
            try:
                os.chdir(self.current_directory)
            except Exception as e:
                print(f"[DEBUG] 切换目录失败: {e}")

            print(f"[DEBUG] 程序启动目录: {self.current_directory}")
            print(f"[DEBUG] 当前工作目录: {os.getcwd()}")

        # 创建全局 cache 目录与缓存文件
        self.cache_directory = get_cache_dir(self)
        try:
            os.makedirs(self.cache_directory, exist_ok=True)
        except Exception as e:
            print(f"[DEBUG] 创建 cache 目录失败: {e}")

        cache_files = ["ZoneCache.json", "ParameterCache.json"]
        for cache_file in cache_files:
            file_path = os.path.join(self.cache_directory, cache_file)
            if not os.path.exists(file_path):
                try:
                    with open(file_path, "w", encoding="utf-8") as f:
                        f.write("{}")
                    print(f"[DEBUG] 在 cache 中创建缓存文件: {cache_file}")
                except Exception as e:
                    print(f"[DEBUG] 创建缓存文件失败 {cache_file}: {e}")

        # 2. 继续初始化
        if not self._embedded:
            self._configure_windows_app_id()
        if self._embedded:
            self.root = parent.winfo_toplevel()
        else:
            self.root = tk.Tk()
            self.root.title("EVE Aura")
            self.root.geometry("1050x761")
        self.window_icon = None
        if not self._embedded:
            self._apply_window_icon()

        # 监控状态 — 正向预警
        self.is_monitoring = False
        self.monitoring_thread = None
        self.capture_region = None

        # 监控状态 — 反预警（独立于正向预警）
        self.reverse_is_monitoring = False
        self.reverse_monitoring_thread = None
        self.reverse_capture_region = None

        # 反预警参数
        self.reverse_alert_duration = 5
        self.reverse_alert_stable_time = 3

        # 正向预警状态 — 触发后一段时间内视为"处于预警状态"
        # 反预警不会在该窗口内进入"监控+提醒"的步骤。
        # 使用单调时钟（time.monotonic），0.0 表示未触发。
        self.forward_alert_until_ts = 0.0

        # 系统设置
        self.tray_icon = None
        self.is_hidden = False
        self.is_topmost = False
        self.user_initiated_exit = False
        self.state_lock = threading.Lock()
        self.shutdown_requested = False
        self.ui_thread_id = threading.get_ident()

        # 图像相关
        self.screenshot_image = None

        # 预览状态
        self.preview_enabled = False
        self.reverse_preview_enabled = False
        self._preview_expire_ts = 0.0
        self._reverse_preview_expire_ts = 0.0

        # 参数设置
        self.check_interval = 0.5
        self.red_pixel_threshold = 3
        self.processing_scale = 0.5

        # 预警屏幕（索引指向 screen_capture.get_monitors() 的结果，0=主屏幕）
        self.monitor_index = 0
        # 屏幕稳定标识（mss unique_id）：优先按它匹配物理屏幕，避免拔插后序号漂移
        self.monitor_id = None

        # 预警时弹出窗口参数
        self.alert_popup_window_enabled = True

        # 界面变量
        self.minimize_to_tray_enabled = tk.BooleanVar(value=False)
        self.show_log_enabled = tk.BooleanVar(value=True)
        self.interval_var = tk.DoubleVar(value=self.check_interval)
        self.red_threshold_var = tk.IntVar(value=self.red_pixel_threshold)
        self.show_region_overlay_var = tk.BooleanVar(value=False)
        self.show_reverse_overlay_var = tk.BooleanVar(value=False)
        self.auto_reverse_on_alert_var = tk.BooleanVar(value=False)
        self.alert_popup_window_var = tk.BooleanVar(value=self.alert_popup_window_enabled)
        self.reverse_alert_duration_var = tk.IntVar(value=self.reverse_alert_duration)
        self.reverse_alert_stable_time_var = tk.IntVar(value=self.reverse_alert_stable_time)

        # UI组件
        self.display_canvas = None
        self.status_text = None
        self.toggle_btn = None
        self.pause_btn = None
        self.preview_btn = None
        self.preview_label = None
        self.reverse_preview_btn = None
        self.reverse_preview_label = None
        self.force_quit_btn = None
        self.set_region_btn = None
        self.region_text = None
        self.reverse_set_region_btn = None
        self.reverse_region_text = None
        self.interval_label = None
        self.red_threshold_label = None
        self.interval_entry = None
        self.red_threshold_entry = None
        self.tray_checkbox = None
        self.show_log_checkbox = None
        self.text_set_btn = None
        self.manual_set_region_btn = None
        self.topmost_btn = None
        self.alert_popup_checkbox = None
        self.reverse_alert_duration_label = None
        self.reverse_alert_duration_entry = None
        self.reverse_alert_stable_time_label = None
        self.reverse_alert_stable_time_entry = None

        # 初始化UI与配置
        if not self._embedded:
            self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        setup_ui(self, parent if self._embedded else None)
        config_manager.load_region_from_cache(self)
        config_manager.load_parameters_from_cache(self)
        self.update_close_protocol()

        # 自动开始监控 (standalone mode only)
        if not self._embedded and self.capture_region is not None:
            self.root.after(100, self.toggle_monitoring)

    # 窗口管理
    def update_close_protocol(self):
        if self.minimize_to_tray_enabled.get():
            self.root.protocol("WM_DELETE_WINDOW", self.minimize_to_tray)
        else:
            self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def on_closing(self):
        if self.minimize_to_tray_enabled.get():
            self.minimize_to_tray()
        else:
            self.user_initiated_exit = True
            with self.state_lock:
                self.is_monitoring = False
                self.reverse_is_monitoring = False
            if self.monitoring_thread and self.monitoring_thread.is_alive():
                safe_call(self.monitoring_thread.stop, timeout=5)
            if self.reverse_monitoring_thread and self.reverse_monitoring_thread.is_alive():
                safe_call(self.reverse_monitoring_thread.stop, timeout=5)
            if self.tray_icon:
                safe_call(self.tray_icon.stop)
            safe_call(self.root.destroy)

    def minimize_to_tray(self):
        minimize_to_tray(self)

    def request_shutdown(self, force=False):
        """Graceful shutdown entry point."""
        with self.state_lock:
            if getattr(self, "shutdown_requested", False) and not force:
                return
            self.shutdown_requested = True
            self.is_monitoring = False
            self.reverse_is_monitoring = False

        if self.monitoring_thread:
            if self.monitoring_thread.is_alive():
                safe_call(self.monitoring_thread.stop, timeout=5)
        if self.reverse_monitoring_thread:
            if self.reverse_monitoring_thread.is_alive():
                safe_call(self.reverse_monitoring_thread.stop, timeout=5)
        try:
            from .ui.tray import _stop_tray
            _stop_tray(self)
        except Exception:
            if self.tray_icon:
                safe_call(self.tray_icon.stop)
        if self._owns_audio_service:
            self.audio_service.shutdown()
        if self._owns_screen_capture:
            self.screen_capture.close()

    def show_window(self):
        show_window(self)

    def quit_application(self):
        quit_application(self)

    # 托盘功能
    def start_monitoring_from_tray(self):
        start_monitoring_from_tray(self)

    def stop_monitoring_from_tray(self):
        stop_monitoring_from_tray(self)

    # 设置变更处理
    def on_tray_setting_change(self):
        config_manager.save_parameters_to_cache(self)
        self.update_close_protocol()

    def on_show_log_setting_change(self):
        config_manager.save_parameters_to_cache(self)
        if not self.show_log_enabled.get():
            self.status_text.delete(1.0, tk.END)

    # 参数更新
    def update_parameter_from_entry(self, param_type):
        config_manager.update_parameter_from_entry(self, param_type)

    def update_interval_label(self, value):
        config_manager.update_interval_label(self, value)

    def update_red_threshold_label(self, value):
        config_manager.update_red_threshold_label(self, value)

    def update_reverse_alert_duration_label(self, value):
        config_manager.update_reverse_alert_duration_label(self, value)

    def update_reverse_alert_stable_time_label(self, value):
        config_manager.update_reverse_alert_stable_time_label(self, value)

    # 日志与显示
    def log_message(self, message):
        log_message(self, message)

    def update_display(self, pil_image, nw, nh):
        update_display(self, pil_image, nw, nh)

    # 监控与预警
    def trigger_alert(self, detection):
        trigger_alert(self, detection)

    def force_quit(self):
        force_quit(self)

    def toggle_topmost(self):
        toggle_topmost(self)

    def toggle_reverse_monitoring(self):
        toggle_reverse_monitoring(self)

    def toggle_monitoring(self):
        toggle_monitoring(self)

    # 区域设置
    def set_capture_region(self):
        set_capture_region(self)

    def run(self):
        if not self._embedded:
            self.root.mainloop()


def main():
    app = GameAlertSystem()
    app.run()


if __name__ == "__main__":
    main()
