# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import threading
import time
from eve_aura.utils.fonts import scaled_font
from PIL import Image, ImageTk

from .monitor_runtime import (
    run_digit_detection as _run_digit_detection,
    run_monitoring_loop,
)
from .region_worker import (
    PoolWorker as _PoolWorker,
    region_pool_active_count,
    shutdown_region_pool,
)
from ..ui import RegionSelectionWindow, RegionOverlay
from eve_aura.ui.collapsible import CollapsibleSection


class MonitorRegion:
    """单个数字行数量监控区域。

    Thread-safety: ``_state_lock`` protects ``is_monitoring``,
    ``capture_region``, and ``monitoring_thread`` — the state that both
    the UI thread and the monitoring thread touch.  Shadow variables
    (``_expected_count``, ``_interval``,
    ``_enabled``) are written exclusively by UI-thread callbacks on
    the UI thread and read exclusively by the monitoring thread —
    CPython's GIL makes simple-type reads/writes atomic in practice.
    """

    def __init__(self, app, region_index, cache_data):
        self.app = app
        self.region_index = region_index
        self.name = f"区域{region_index + 1}"

        self.interval_var = tk.DoubleVar(value=cache_data.get("interval", 0.5))
        self.expected_count_var = tk.IntVar(
            value=cache_data.get("expected_count", 5)
        )

        # Plain Python shadow variables — background threads read THESE,
        # NEVER the tkinter vars above. Traces keep them in sync.
        # Clamp interval to a sane floor so a stale cache value of 0.1 s
        # doesn't turn the worker into a tight OCR loop.
        self._interval = max(0.2, float(cache_data.get("interval", 0.5)))
        self._expected_count = cache_data.get("expected_count", 5)

        # Wire traces so the shadows stay current when tk vars change.
        self.interval_var.trace("w", lambda *_: setattr(
            self, "_interval", max(0.2, self.interval_var.get())))
        self.expected_count_var.trace("w", self._sync_expected_count)

        # Shared state — protected by _state_lock
        self._state_lock = threading.Lock()
        self.is_monitoring = False
        self.monitoring_thread = None
        self.capture_region = cache_data.get("capture_region", None)

        self._stop_event = threading.Event()
        self.overlay = RegionOverlay(app, region_index)

        # UI 刷新降频（秒）
        self.ui_refresh_interval = 0.2
        self._last_ui_update_ts = 0.0
        self._last_status_update_ts = 0.0
        self._status_update_interval = 0.5  # 状态文字最多每秒更新2次
        self._pending_status = None  # (text, foreground) tuple debounced

        self.enabled_var = tk.BooleanVar(value=cache_data.get("enabled", True))
        self._enabled = cache_data.get("enabled", True)
        self.enabled_var.trace("w", lambda *_: setattr(
            self, "_enabled", self.enabled_var.get()))

        self.select_btn = None
        self.start_btn = None
        self.region_label = None
        self.status_label = None
        self.display_canvas = None
        self.enable_check = None
        self.display_photo = None
        self._log_callback = None  # 由 RatHelperView 注入

    def _sync_expected_count(self, *_args) -> None:
        try:
            self._expected_count = max(1, min(99, self.expected_count_var.get()))
        except (tk.TclError, TypeError, ValueError):
            pass

    def setup_ui(self, parent_frame):
        """为单个区域创建 UI 控件"""
        main_frame = ttk.Frame(parent_frame)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        title_frame = ttk.Frame(main_frame)
        title_frame.pack(fill=tk.X, pady=2)
        ttk.Label(title_frame, text=self.name, font=scaled_font(0.85, bold=True)).pack(side=tk.LEFT)

        self.enable_check = ttk.Checkbutton(
            title_frame,
            text="启用",
            variable=self.enabled_var,
            command=self.on_enabled_change,
        )
        self.enable_check.pack(side=tk.RIGHT)

        status = ttk.Frame(main_frame)
        status.pack(fill=tk.X, padx=3, pady=2)
        if self.capture_region:
            self.status_label = ttk.Label(status, text="就绪 - 区域已加载", font=scaled_font(0.75))
        else:
            self.status_label = ttk.Label(status, text="请选择区域", font=scaled_font(0.75))
        self.status_label.pack()

        control = CollapsibleSection(main_frame, "控制面板")
        control.pack(fill=tk.X, padx=3, pady=2)

        btn_frame = ttk.Frame(control.body)
        btn_frame.pack(fill=tk.X, pady=2)

        self.select_btn = ttk.Button(btn_frame, text="选择区域", command=self.select_region, width=8)
        self.select_btn.pack(side=tk.LEFT, padx=2)

        self.start_btn = ttk.Button(btn_frame, text="开始", command=self.toggle_monitoring, width=8)
        self.start_btn.pack(side=tk.LEFT, padx=2)

        if self.capture_region:
            x, y, w, h = self.capture_region
            self.region_label = ttk.Label(control.body, text=f"({x}, {y}, {w}x{h})", font=scaled_font(0.75))
        else:
            self.region_label = ttk.Label(control.body, text="未设置区域", font=scaled_font(0.75))
        self.region_label.pack(anchor="w", pady=1)

        # ── 参数区：检测周期 + 理论数量 ──
        params = ttk.Frame(control.body)
        params.pack(fill=tk.X, pady=2)

        # 检测周期 (0.1s ~ 10.0s)
        ttk.Label(params, text="周期:", font=scaled_font(0.75)).grid(
            row=0, column=0, sticky="w", padx=2)
        self.interval_var.trace(
            "w", lambda *args: self.in_label.config(
                text=f"{self.interval_var.get():.1f}s"))
        scale_int = ttk.Scale(
            params, from_=0.1, to=10.0, variable=self.interval_var,
            orient=tk.HORIZONTAL, length=80)
        scale_int.grid(row=0, column=1, padx=2)
        self.in_label = ttk.Label(
            params, width=5,
            text=f"{self.interval_var.get():.1f}s",
            font=scaled_font(0.75))
        self.in_label.grid(row=0, column=2)

        ttk.Label(params, text="理论数量:", font=scaled_font(0.75)).grid(
            row=0, column=3, sticky="w", padx=2)
        expected_spin = ttk.Spinbox(
            params,
            from_=1,
            to=99,
            textvariable=self.expected_count_var,
            width=5,
        )
        expected_spin.grid(row=0, column=4, padx=2)

        display = CollapsibleSection(main_frame, "画面")
        display.pack(fill=tk.BOTH, expand=True, padx=3, pady=2)
        self.display_canvas = tk.Canvas(display.body, bg="#1a1a1a", height=80)
        self.display_canvas.pack(fill=tk.BOTH, expand=True)

        show_overlay = getattr(self.app, "show_overlay_var", None)
        if show_overlay is None:
            show_overlay = getattr(self.app, "_show_overlay_var", None)
        if self.capture_region and show_overlay is not None and show_overlay.get():
            self.overlay.show(self.capture_region)

    def on_enabled_change(self):
        """启用开关变化"""
        enabled = self.enabled_var.get()
        if not enabled and self.is_monitoring:
            self.stop_monitoring()
        if hasattr(self.app, "save_all_regions_cache"):
            self.app.save_all_regions_cache()
        elif hasattr(self.app, "_save_cache"):
            self.app._save_cache()
        if hasattr(self.app, "update_home_status"):
            self.app.update_home_status()
        elif hasattr(self.app, "_update_ui_state"):
            self.app._update_ui_state()

    def get_current_config(self):
        """获取当前配置"""
        return {
            "interval": self.interval_var.get(),
            "expected_count": self._expected_count,
            "capture_region": self.capture_region,
            "enabled": self.enabled_var.get(),
        }

    def _schedule_status_update(self, text: str, foreground: str) -> None:
        """Debounced status-label update — at most once per _status_update_interval.

        Safe to call from any thread.  Avoids flooding the Tk event loop
        with ``after(0, …)`` callbacks when the detection interval is short.
        """
        now = time.monotonic()
        if now - self._last_status_update_ts < self._status_update_interval:
            self._pending_status = (text, foreground)
            return
        self._last_status_update_ts = now
        self._pending_status = None

        def _apply():
            if self.status_label is not None:
                self.status_label.config(text=text, foreground=foreground)
            # Flush any update that arrived while this one was pending.
            pending = self._pending_status
            if pending is not None:
                self._pending_status = None
                if self.status_label is not None:
                    self.status_label.config(text=pending[0], foreground=pending[1])

        ui_dispatcher = getattr(self.app, "ui_dispatcher", None)
        if ui_dispatcher is not None:
            ui_dispatcher.schedule_status_update(_apply)
        else:
            self.app.root.after(0, _apply)

    def select_region(self):
        if self.is_monitoring:
            messagebox.showwarning("提示", f"{self.name}请先停止监控")
            return
        if not self.enabled_var.get():
            messagebox.showwarning("提示", f"{self.name}请先启用该区域")
            return
        if self.select_btn is not None:
            self.select_btn.config(state="disabled")

        selector = RegionSelectionWindow(self.app.root)
        region = selector.run()

        if region:
            with self._state_lock:
                self.capture_region = region
            x, y, w, h = region
            if self.region_label is not None:
                self.region_label.config(text=f"({x}, {y}, {w}x{h})")
            show_overlay = getattr(self.app, "show_overlay_var", None)
            if show_overlay is not None and show_overlay.get():
                self.overlay.show(region)
            elif hasattr(self.app, "_show_overlay_var") and self.app._show_overlay_var.get():
                self.overlay.show(region)
            if hasattr(self.app, "save_all_regions_cache"):
                self.app.save_all_regions_cache()
            elif hasattr(self.app, "_save_cache"):
                self.app._save_cache()
            # 通知外层刷新 UI
            if hasattr(self.app, "_update_ui_state"):
                self.app._update_ui_state()
        if self.select_btn is not None:
            self.select_btn.config(state="normal")

    def prepare_display_image(self, image_bgr):
        """Pre-process a BGR screenshot for display — safe to call from any thread.

        Returns (pil_image, nw, nh) ready for ``update_display``, or
        (None, 0, 0) on failure.
        """
        if image_bgr is None:
            return None, 0, 0
        try:
            annotated = image_bgr.copy()

            h, w = annotated.shape[:2]
            try:
                cw = max(100, self.display_canvas.winfo_width())
                ch = max(100, self.display_canvas.winfo_height())
            except Exception:
                cw, ch = getattr(self, '_cached_canvas_size', (200, 100))
            scale = min(cw / w, ch / h, 1.0)
            nw, nh = int(w * scale), int(h * scale)

            resized = cv2.resize(annotated, (nw, nh), interpolation=cv2.INTER_LINEAR)

            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            return pil_img, nw, nh
        except Exception as e:
            print(f"{self.name} prepare_display_image failed: {e}")
            return None, 0, 0

    def update_display(self, pil_image, nw, nh):
        """Render a pre-processed PIL image onto the region canvas.

        Must be called on the UI thread.
        """
        if pil_image is None:
            return
        try:
            cw = max(100, self.display_canvas.winfo_width())
            ch = max(100, self.display_canvas.winfo_height())
            self._cached_canvas_size = (cw, ch)

            self.display_photo = ImageTk.PhotoImage(pil_image)
            self.display_canvas.delete("all")
            x = (cw - nw) // 2
            y = (ch - nh) // 2
            self.display_canvas.create_image(x, y, anchor=tk.NW, image=self.display_photo)
        except Exception as e:
            print(f"{self.name}显示失败: {e}")

    def _capture_frame_bgr(self):
        """mss 优先截图，失败回退 pyautogui。返回 BGR ndarray。

        Only called from the monitoring thread.
        """
        with self._state_lock:
            region = self.capture_region

        if not region:
            return None

        x, y, w, h = region
        return self.app.screen_capture.grab(x, y, w, h)

    def monitoring_loop(self):
        """Run capture and detection on a background worker."""
        run_monitoring_loop(self)

    def toggle_monitoring(self):
        """Start or stop monitoring for this region."""
        if not self.capture_region:
            messagebox.showwarning("提示", f"{self.name}请先选择监控区域")
            return

        if not self.enabled_var.get():
            messagebox.showwarning("提示", f"{self.name}请先启用该区域")
            return

        if not self.is_monitoring:
            with self._state_lock:
                if self.monitoring_thread and self.monitoring_thread.is_alive():
                    self._stop_event.set()
                    self.is_monitoring = False
                else:
                    self._stop_event.clear()

            if self.monitoring_thread and self.monitoring_thread.is_alive():
                if hasattr(self.monitoring_thread, "stop"):
                    self.monitoring_thread.stop(timeout=5.0)
                else:
                    self.monitoring_thread.join(timeout=5.0)
                if self.monitoring_thread.is_alive():
                    messagebox.showwarning("提示", f"{self.name}无法停止之前的监控线程，请稍后重试")
                    return

            with self._state_lock:
                self.is_monitoring = True

            if self.start_btn is not None:
                self.start_btn.config(text="停止")
            if self.select_btn is not None:
                self.select_btn.config(state="disabled")
            show_overlay = getattr(self.app, "show_overlay_var", None)
            if show_overlay is not None and show_overlay.get():
                self.overlay.show(self.capture_region)
            elif self.capture_region and self.app._show_overlay_var and self.app._show_overlay_var.get():
                self.overlay.show(self.capture_region)

            with self._state_lock:
                self.monitoring_thread = _PoolWorker(
                    region=self,
                    name=f"rathelper-{self.name}",
                )
                self.monitoring_thread.start()

            if self.status_label is not None:
                self.status_label.config(text="运行中...", foreground="#0066cc")
            if hasattr(self.app, "update_home_status"):
                self.app.update_home_status()
            if hasattr(self.app, "_update_ui_state"):
                self.app._update_ui_state()

        else:
            self._stop_event.set()

            with self._state_lock:
                self.is_monitoring = False

            if self.start_btn is not None:
                self.start_btn.config(text="开始")
            if self.select_btn is not None:
                self.select_btn.config(state="normal")
            self.overlay.hide()

            with self._state_lock:
                thread = self.monitoring_thread
            if thread and thread.is_alive():
                if hasattr(thread, "stop"):
                    thread.stop(timeout=5.0)
                else:
                    thread.join(timeout=5.0)
            if self.status_label is not None:
                self.status_label.config(text="已停止", foreground="black")
            if hasattr(self.app, "update_home_status"):
                self.app.update_home_status()
            if hasattr(self.app, "_update_ui_state"):
                self.app._update_ui_state()

    def start_monitoring(self):
        """外部调用启动监控"""
        if self.capture_region and not self.is_monitoring:
            self.toggle_monitoring()

    def stop_monitoring(self):
        """外部调用停止监控"""
        if self.is_monitoring:
            self.toggle_monitoring()
