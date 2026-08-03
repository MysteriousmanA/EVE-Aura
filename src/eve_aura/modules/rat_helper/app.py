# -*- coding: utf-8 -*-
import time
import tkinter as tk
from tkinter import ttk, messagebox
import os
import sys
from PIL import Image, ImageDraw

from .config import load_cache, save_cache
from .services import MonitorRegion
from .ui.range_axis import BlacknessRangeAxis
from eve_aura.utils.safe import safe_call


class RatHelperView:
    """刷怪助手（嵌入式视图）— 单区域监控，UI 风格对齐 local_alert"""

    def __init__(
        self,
        parent,
        app_root,
        embedded=True,
        audio_service=None,
        screen_capture=None,
        process_pool=None,
        ui_dispatcher=None,
    ):
        self.root = app_root
        self.frame = ttk.Frame(parent)
        self.embedded = embedded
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

        cache = load_cache()

        # 单区域
        self.region = MonitorRegion(self, 0, cache["regions"][0])

        # 调试预览状态
        self.preview_enabled = False
        self._preview_expire_ts = 0.0

        # UI 元素引用
        self.btn_toggle = None
        self.preview_btn = None
        self.preview_label = None
        self._status_text = None
        self._status_label = None
        self._region_text = None
        self.display_canvas = None
        self._show_overlay_var = tk.BooleanVar(value=cache.get("show_overlay", True))
        self._show_log_var = tk.BooleanVar(value=True)

        # 将日志回调注入 MonitorRegion
        self.region._log_callback = self._log

        self._setup_ui(cache)

        # 启动时自动开启监控
        self.root.after(100, self._auto_start)

    # ── UI ──────────────────────────────────────────────────────────

    def _setup_ui(self, cache):
        # ── 控制面板 ──
        control_frame = ttk.LabelFrame(self.frame, text="控制面板", padding="8")
        control_frame.pack(fill=tk.X, padx=6, pady=(6, 4))

        button_row = ttk.Frame(control_frame)
        button_row.pack(fill=tk.X)

        self.btn_toggle = tk.Button(
            button_row,
            text="开始监控",
            command=self._toggle_monitoring,
            width=12,
            fg="green",
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            activeforeground="green",
            cursor="hand2",
        )
        self.btn_toggle.pack(side=tk.LEFT, padx=5)

        ttk.Button(
            button_row, text="选择区域",
            command=self.region.select_region, width=10,
        ).pack(side=tk.LEFT, padx=5)

        ttk.Checkbutton(
            button_row,
            text="识别区蓝框",
            variable=self._show_overlay_var,
            command=self._toggle_overlay,
        ).pack(side=tk.LEFT, padx=10)

        ttk.Button(
            button_row, text="测试声音",
            command=lambda: self.audio_service.play_beep_async("rat-helper-test"), width=10,
        ).pack(side=tk.LEFT, padx=5)

        # ── 监控区域 ──
        region_frame = ttk.LabelFrame(self.frame, text="监控区域", padding="8")
        region_frame.pack(fill=tk.X, padx=6, pady=(0, 4))

        region_row = ttk.Frame(region_frame)
        region_row.pack(fill=tk.X)
        self._region_text = ttk.Entry(region_row, width=50)
        self._region_text.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        if self.region.capture_region:
            x, y, w, h = self.region.capture_region
            self._region_text.insert(0, f"{x}, {y}, {w}x{h}")
        else:
            self._region_text.insert(0, "未选择区域 — 请点击上方「选择区域」按钮")
        self._region_text.configure(state="readonly")

        # ── 黑度范围设置 ──
        ranges_frame = ttk.LabelFrame(self.frame, text="黑度范围设置（数轴）", padding="8")
        ranges_frame.pack(fill=tk.X, padx=6, pady=(0, 4))

        initial_ranges = cache["regions"][0].get("blackness_ranges", [[65.0, 80.0]])
        self._range_axis = BlacknessRangeAxis(
            ranges_frame,
            ranges=initial_ranges,
            on_change=self._on_ranges_changed,
        )
        self._range_axis.pack(fill=tk.X, padx=4, pady=(0, 4))

        # 分隔线
        ttk.Separator(ranges_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=2)

        # ── 检测参数 ──
        params_inner = ttk.Frame(ranges_frame)
        params_inner.pack(fill=tk.X, pady=2)

        def _add_slider_row(label, var, from_, to, fmt, help_text):
            row = ttk.Frame(params_inner)
            row.pack(fill=tk.X, pady=3)
            ttk.Label(row, text=label, width=14).pack(side=tk.LEFT)
            scale = ttk.Scale(
                row, from_=from_, to=to, variable=var,
                orient=tk.HORIZONTAL, length=180,
            )
            scale.pack(side=tk.LEFT, padx=5)
            val_label = ttk.Label(row, width=6)
            val_label.pack(side=tk.LEFT, padx=5)
            var.trace("w", lambda *_, v=var, l=val_label, f=fmt: l.config(text=f.format(v.get())))
            val_label.config(text=fmt.format(var.get()))
            ttk.Label(row, text=help_text, foreground="gray").pack(side=tk.LEFT, padx=6)

        _add_slider_row(
            "检测周期",
            self.region.interval_var, 0.1, 10.0,
            "{:.1f}s",
            "每次检测的间隔时间，越短响应越快",
        )
        _add_slider_row(
            "提醒次数",
            self.region.alert_count_var, 1, 5,
            "{}次",
            "超过此次数后不再发声，仅显示状态",
        )

        # ── 配置按钮行 ──
        btn_row = ttk.Frame(ranges_frame)
        btn_row.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(btn_row, text="保存配置", command=self._save_cache).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_row, text="重置配置", command=self._reset_config).pack(side=tk.LEFT, padx=5)
        self._status_label = ttk.Label(btn_row, text="就绪", foreground="gray")
        self._status_label.pack(side=tk.RIGHT, padx=5)

        # ── 状态日志 ──
        log_frame = ttk.LabelFrame(self.frame, text="状态", padding="6")
        log_frame.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 4))

        # 日志开关
        log_toolbar = ttk.Frame(log_frame)
        log_toolbar.pack(fill=tk.X, pady=(0, 2))
        ttk.Checkbutton(
            log_toolbar, text="显示日志", variable=self._show_log_var,
        ).pack(side=tk.LEFT)

        log_scroll = ttk.Scrollbar(log_frame)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._status_text = tk.Text(
            log_frame, height=5, yscrollcommand=log_scroll.set,
            state="disabled", wrap="word",
        )
        self._status_text.pack(fill=tk.BOTH, expand=True)
        log_scroll.config(command=self._status_text.yview)

        # ── 实时画面 ──
        display_frame = ttk.LabelFrame(self.frame, text="实时画面", padding="6")
        display_frame.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 4))

        display_toolbar = ttk.Frame(display_frame)
        display_toolbar.pack(fill=tk.X, pady=(0, 4))
        self.preview_btn = ttk.Button(
            display_toolbar,
            text="🔍 调试预览 (10秒)",
            command=self._enable_preview,
            width=18,
        )
        self.preview_btn.pack(side=tk.LEFT, padx=2)
        self.preview_label = ttk.Label(display_toolbar, text="预览已关闭", foreground="gray")
        self.preview_label.pack(side=tk.LEFT, padx=8)

        self.display_canvas = tk.Canvas(display_frame, height=140, bg="#1a1a1a")
        self.display_canvas.pack(fill=tk.BOTH, expand=True)
        self.region.display_canvas = self.display_canvas

    # ── preview ────────────────────────────────────────────────────

    def _enable_preview(self):
        self.preview_enabled = True
        self._preview_expire_ts = time.monotonic() + 10.0
        self.preview_label.config(text="预览中... 10秒后自动关闭", foreground="#0066cc")
        self.preview_btn.config(state="disabled")
        self._log("调试预览已开启，10秒后自动关闭")
        self._check_preview_expiry()

    def _check_preview_expiry(self):
        if not self.preview_enabled:
            return
        remaining = self._preview_expire_ts - time.monotonic()
        if remaining <= 0:
            self.preview_enabled = False
            self.preview_label.config(text="预览已关闭", foreground="gray")
            self.preview_btn.config(state="normal")
            try:
                self.display_canvas.delete("all")
            except Exception:
                pass
            self._log("调试预览已自动关闭")
            return
        self.preview_label.config(
            text=f"预览中... {int(remaining)}秒后关闭", foreground="#0066cc"
        )
        self.root.after(1000, self._check_preview_expiry)

    # ── logging ────────────────────────────────────────────────────

    def _log(self, msg):
        """线程安全地将消息写入状态日志（由 MonitorRegion 的后台线程调用）。"""
        if not self._show_log_var.get():
            return
        def _write():
            self._status_text.configure(state="normal")
            timestamp = time.strftime("%H:%M:%S")
            self._status_text.insert(tk.END, f"[{timestamp}] {msg}\n")
            self._status_text.see(tk.END)
            self._status_text.configure(state="disabled")
        if self.ui_dispatcher is not None:
            self.ui_dispatcher.schedule_status_update(_write)
        else:
            self.root.after(0, _write)

    # ── actions ─────────────────────────────────────────────────────

    def _on_ranges_changed(self, ranges):
        """黑度范围变化时同步到 MonitorRegion（线程安全）。"""
        self.region._blackness_ranges = [list(r) for r in ranges]

    def _auto_start(self):
        if self.region.enabled_var.get():
            self.region.start_monitoring()
            self._update_ui_state()

    def start_all_regions(self):
        self._auto_start()

    def save_all_regions_cache(self):
        self._save_cache()

    def update_home_status(self):
        self._update_ui_state()

    def _toggle_monitoring(self):
        if self.region.is_monitoring:
            self.region.stop_monitoring()
        else:
            self.region.start_monitoring()
        self._update_ui_state()

    def _update_ui_state(self):
        if self.region.is_monitoring:
            self.btn_toggle.configure(text="停止监控", fg="red", activeforeground="red")
            self._log("监控已启动")
        else:
            self.btn_toggle.configure(text="开始监控", fg="green", activeforeground="green")
            self._log("监控已停止")

        if self.region.capture_region:
            x, y, w, h = self.region.capture_region
            self._region_text.configure(state="normal")
            self._region_text.delete(0, tk.END)
            self._region_text.insert(0, f"{x}, {y}, {w}x{h}")
            self._region_text.configure(state="readonly")

    def _toggle_overlay(self):
        show = self._show_overlay_var.get()
        if show and self.region.capture_region:
            self.region.overlay.show(self.region.capture_region)
        else:
            self.region.overlay.hide()
        self._save_cache()
        self._log(f"识别区蓝框已{'显示' if show else '隐藏'}")

    def _save_cache(self):
        save_cache(
            [self.region.get_current_config()],
            show_overlay=self._show_overlay_var.get(),
        )
        self._status_label.config(text="配置已保存")

    def _reset_config(self):
        if messagebox.askyesno("确认", "确定要重置配置为默认值吗？"):
            from .config import _default_region
            default = _default_region()
            self._range_axis.set_ranges(default["blackness_ranges"])
            self.region._blackness_ranges = [list(r) for r in default["blackness_ranges"]]
            self.region.interval_var.set(default["interval"])
            self.region.alert_count_var.set(default["alert_count"])
            self.region.enabled_var.set(default["enabled"])
            with self.region._state_lock:
                self.region.capture_region = None
            self.region.overlay.hide()
            if self.region.region_label:
                self.region.region_label.config(text="未设置区域")
            if self.region.status_label:
                self.region.status_label.config(text="请选择区域")
            save_cache([default], show_overlay=True)
            self._show_overlay_var.set(True)
            self._update_ui_state()
            self._log("配置已重置为默认值")
            messagebox.showinfo("成功", "配置已重置为默认值")

    # ── lifecycle ───────────────────────────────────────────────────

    def on_closing(self):
        if self.embedded:
            return
        self._quit()

    def force_quit(self):
        self._quit()

    def shutdown(self):
        self.region._stop_event.set()
        with self.region._state_lock:
            self.region.is_monitoring = False
        self.region.overlay.hide()
        worker = self.region.monitoring_thread
        if worker and worker.is_alive():
            if hasattr(worker, "stop"):
                worker.stop(timeout=5.0)
            else:
                worker.join(timeout=5.0)
        self._save_cache()
        if self._owns_audio_service:
            self.audio_service.shutdown()
        if self._owns_screen_capture:
            self.screen_capture.close()

    def _quit(self):
        self.shutdown()
        self.root.after(0, self.root.destroy)


class RatHelperApp:
    """Standalone owner for the rat-helper view and its region pool."""

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("刷怪助手")
        self.root.geometry("900x700")
        self.view = RatHelperView(self.root, self.root, embedded=False)
        self.view.frame.pack(fill=tk.BOTH, expand=True)
        self._closed = False
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        safe_call(self.view.shutdown)
        from .services.region_worker import shutdown_region_pool

        safe_call(shutdown_region_pool, wait=True, timeout=5.0)
        safe_call(self.root.destroy)

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    RatHelperApp().run()


if __name__ == "__main__":
    main()
