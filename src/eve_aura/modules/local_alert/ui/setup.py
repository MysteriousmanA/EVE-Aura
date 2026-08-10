import time
import tkinter as tk
from tkinter import ttk

from .actions import set_region_from_text, set_reverse_region_from_text
from eve_aura.ui.collapsible import CollapsibleSection
from eve_aura.utils.fonts import scaled_font
from .logging import log_message
from .overlays import RegionOverlayWindow
from .selectors import get_monitor_display_names


# ── Alert-only content builder (shared by standalone & embedded modes) ──

def _enable_debug_preview(app, reverse=False):
    """启用实时画面预览，10 秒后自动关闭。

    Args:
        reverse: True=反预警区域预览, False=正向预警区域预览
    """
    if reverse:
        app.reverse_preview_enabled = True
        app._reverse_preview_expire_ts = time.monotonic() + 10.0
        app.reverse_preview_btn.config(state="disabled")
        app.reverse_preview_label.config(text="预览中... 10秒后关闭", foreground="#0066cc")
        app.log_message("反预警调试预览已开启，10秒后自动关闭")
    else:
        app.preview_enabled = True
        app._preview_expire_ts = time.monotonic() + 10.0
        app.preview_btn.config(state="disabled")
        app.preview_label.config(text="预览中... 10秒后关闭", foreground="#0066cc")
        app.log_message("正向预警调试预览已开启，10秒后自动关闭")
    _check_preview_expiry(app, reverse=reverse)


def _check_preview_expiry(app, reverse=False):
    """检查预览是否到期，到期则关闭。"""
    if reverse:
        if not getattr(app, "reverse_preview_enabled", False):
            return
        remaining = app._reverse_preview_expire_ts - time.monotonic()
    else:
        if not getattr(app, "preview_enabled", False):
            return
        remaining = app._preview_expire_ts - time.monotonic()

    if remaining <= 0:
        if reverse:
            app.reverse_preview_enabled = False
            app.reverse_preview_label.config(text="反预警预览已关闭", foreground="gray")
            app.reverse_preview_btn.config(state="normal")
        else:
            app.preview_enabled = False
            app.preview_label.config(text="正向预览已关闭", foreground="gray")
            app.preview_btn.config(state="normal")
        try:
            app.display_canvas.delete("all")
        except Exception:
            pass
        app.log_message("调试预览已自动关闭")
        return

    label = app.reverse_preview_label if reverse else app.preview_label
    label.config(
        text=f"预览中... {int(remaining)}秒后关闭", foreground="#0066cc"
    )
    app.root.after(1000, lambda: _check_preview_expiry(app, reverse=reverse))


def _toggle_overlay(app, reverse=False):
    """切换区域框显示/隐藏。"""
    from ..config.parameters import save_parameters_to_cache
    if reverse:
        show = app.show_reverse_overlay_var.get()
        if show:
            if app.reverse_is_monitoring and hasattr(app, "reverse_region_overlay"):
                app.reverse_region_overlay.show("reverse")
        else:
            if hasattr(app, "reverse_region_overlay"):
                app.reverse_region_overlay.hide()
    else:
        show = app.show_region_overlay_var.get()
        if show:
            if app.is_monitoring and hasattr(app, "region_overlay"):
                app.region_overlay.show("normal")
        else:
            if hasattr(app, "region_overlay"):
                app.region_overlay.hide()
    save_parameters_to_cache(app)


def _build_alert_content(parent, app):
    """Build the alert-specific UI directly into `parent` (no sidebar/tabs)."""

    # -- Control panel --
    control_frame = CollapsibleSection(parent, "控制面板", config_manager=app.config_manager, namespace="local_alert")
    control_frame.pack(fill=tk.X, pady=(0, 0))

    button_row = ttk.Frame(control_frame.body)
    button_row.pack(fill=tk.X)
    app.toggle_btn = tk.Button(
        button_row,
        text="开始预警",
        command=lambda: app.toggle_monitoring(),
        width=12,
        fg="green",
        relief=tk.FLAT,
        borderwidth=0,
        highlightthickness=0,
        activeforeground="green",
        cursor="hand2",
    )
    app.toggle_btn.pack(side=tk.LEFT, padx=5)

    app.pause_btn = ttk.Button(
        button_row,
        text="来白反预警",
        command=lambda: app.toggle_reverse_monitoring(),
        style="Blue.TButton",
        width=12,
    )
    app.pause_btn.pack(side=tk.LEFT, padx=5)

    app.auto_reverse_on_alert_checkbox = ttk.Checkbutton(
        button_row,
        text="自动开启反预警",
        variable=app.auto_reverse_on_alert_var,
    )
    app.auto_reverse_on_alert_checkbox.pack(side=tk.LEFT, padx=5)

    # -- 第二行：预警屏幕与区域框显示 --
    monitor_row = ttk.Frame(control_frame.body)
    monitor_row.pack(fill=tk.X, pady=(4, 0))

    def _refresh_monitor_list():
        names = get_monitor_display_names(app)
        current = app.monitor_combo.current()
        app.monitor_combo.configure(values=names)
        if 0 <= current < len(names):
            app.monitor_combo.current(current)
        else:
            app.monitor_combo.current(min(app.monitor_index, len(names) - 1))

    def _on_monitor_selected():
        idx = app.monitor_combo.current()
        if idx < 0:
            return
        app.monitor_index = idx
        # 记录所选屏幕的稳定标识（mss unique_id），拔插后优先按它匹配
        app.monitor_id = None
        try:
            monitors = app.screen_capture.get_monitors()
            if 0 <= idx < len(monitors):
                unique_id = monitors[idx].get("unique_id")
                if unique_id:
                    app.monitor_id = str(unique_id)
        except Exception:
            pass
        app.log_message(f"预警屏幕已切换为: {app.monitor_combo.get()}")
        from ..config.parameters import save_parameters_to_cache
        save_parameters_to_cache(app)

    ttk.Label(monitor_row, text="预警屏幕:").pack(side=tk.LEFT, padx=5)
    app.monitor_combo = ttk.Combobox(
        monitor_row,
        state="readonly",
        width=12,
        postcommand=_refresh_monitor_list,
    )
    app.monitor_combo.pack(side=tk.LEFT, padx=5)
    app.monitor_combo.bind("<<ComboboxSelected>>", lambda e: _on_monitor_selected())
    _refresh_monitor_list()

    app.show_region_overlay_checkbox = ttk.Checkbutton(
        monitor_row,
        text="预警绿框",
        variable=app.show_region_overlay_var,
        command=lambda: _toggle_overlay(app, reverse=False),
    )
    app.show_region_overlay_checkbox.pack(side=tk.LEFT, padx=5)

    app.show_reverse_overlay_checkbox = ttk.Checkbutton(
        monitor_row,
        text="反预警蓝框",
        variable=app.show_reverse_overlay_var,
        command=lambda: _toggle_overlay(app, reverse=True),
    )
    app.show_reverse_overlay_checkbox.pack(side=tk.LEFT, padx=5)

    # -- Forward region --
    fwd_frame = CollapsibleSection(parent, "正向预警区域", config_manager=app.config_manager, namespace="local_alert")
    fwd_frame.pack(fill=tk.X, pady=(0, 0))

    fwd_text_row = ttk.Frame(fwd_frame.body)
    fwd_text_row.pack(fill=tk.X, pady=(0, 6))
    app.region_text = ttk.Entry(fwd_text_row, width=30)
    app.region_text.pack(side=tk.LEFT, padx=5)
    app.text_set_btn = ttk.Button(
        fwd_text_row,
        text="从文本设置",
        width=8,
        command=lambda: set_region_from_text(app),
    )
    app.text_set_btn.pack(side=tk.LEFT, padx=5)
    app.set_region_btn = ttk.Button(
        fwd_text_row,
        text="框选区域",
        width=8,
        command=lambda: _open_region_selector(app, reverse=False),
    )
    app.set_region_btn.pack(side=tk.LEFT, padx=5)
    app.manual_set_region_btn = None

    # -- Reverse region --
    rev_frame = CollapsibleSection(parent, "反预警区域", config_manager=app.config_manager, namespace="local_alert")
    rev_frame.pack(fill=tk.X, pady=(0, 0))

    rev_text_row = ttk.Frame(rev_frame.body)
    rev_text_row.pack(fill=tk.X, pady=(0, 6))
    app.reverse_region_text = ttk.Entry(rev_text_row, width=30)
    app.reverse_region_text.pack(side=tk.LEFT, padx=5)
    ttk.Button(
        rev_text_row,
        text="从文本设置",
        width=8,
        command=lambda: set_reverse_region_from_text(app),
    ).pack(side=tk.LEFT, padx=5)
    app.reverse_set_region_btn = ttk.Button(
        rev_text_row,
        text="框选区域",
        width=8,
        command=lambda: _open_region_selector(app, reverse=True),
    )
    app.reverse_set_region_btn.pack(side=tk.LEFT, padx=5)

    # -- Thresholds --
    thresholds_frame = CollapsibleSection(parent, "阈值设置", config_manager=app.config_manager, namespace="local_alert")
    thresholds_frame.pack(fill=tk.X, pady=(0, 0))

    def _add_entry_row(label, entry_attr, on_apply, help_text):
        row = ttk.Frame(thresholds_frame.body)
        row.pack(fill=tk.X, pady=3)
        ttk.Label(row, text=label, width=14, font=scaled_font(0.95)).pack(side=tk.LEFT)
        entry = ttk.Entry(row, width=8)
        entry.pack(side=tk.LEFT, padx=5)
        setattr(app, entry_attr, entry)
        ttk.Button(row, text="应用", width=6, command=on_apply).pack(side=tk.LEFT, padx=5)
        ttk.Label(
            row, text=help_text, foreground="gray", font=scaled_font(0.8)
        ).pack(side=tk.LEFT, padx=6)

    app.interval_label = ttk.Label(thresholds_frame, text=f"{app.check_interval:.1f}")
    _add_entry_row(
        "检测间隔/秒",
        "interval_entry",
        lambda: app.update_parameter_from_entry("interval"),
        "此参数决定截图频率；间隔越低响应越及时，但性能开销更大",
    )
    app.interval_entry.insert(0, str(app.check_interval))

    app.red_threshold_label = ttk.Label(thresholds_frame, text=str(app.red_pixel_threshold))
    _add_entry_row(
        "红色阈值",
        "red_threshold_entry",
        lambda: app.update_parameter_from_entry("red"),
        "红色像素数达到阈值时触发预警",
    )
    app.red_threshold_entry.insert(0, str(app.red_pixel_threshold))

    app.reverse_alert_duration_label = ttk.Label(
        thresholds_frame, text=str(app.reverse_alert_duration)
    )
    _add_entry_row(
        "反预警提醒时长/秒",
        "reverse_alert_duration_entry",
        lambda: app.update_parameter_from_entry("reverse_duration"),
        "红色像素低于阈值后提醒的时长",
    )
    app.reverse_alert_duration_entry.insert(0, str(app.reverse_alert_duration))

    app.reverse_alert_stable_time_label = ttk.Label(
        thresholds_frame, text=str(app.reverse_alert_stable_time)
    )
    _add_entry_row(
        "反预警监控时长/秒",
        "reverse_alert_stable_time_entry",
        lambda: app.update_parameter_from_entry("reverse_stable"),
        "红色像素低于阈值以触发提醒所需持续的时间",
    )
    app.reverse_alert_stable_time_entry.insert(0, str(app.reverse_alert_stable_time))

    # -- Log --（平时折叠，点击标题栏展开）
    log_frame = CollapsibleSection(parent, "日志", collapsed=True, config_manager=app.config_manager, namespace="local_alert")
    log_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 0))

    # 日志开关
    log_toolbar = ttk.Frame(log_frame.body)
    log_toolbar.pack(fill=tk.X, pady=(0, 2))
    app.show_log_checkbox = ttk.Checkbutton(
        log_toolbar, text="显示日志", variable=app.show_log_enabled,
    )
    app.show_log_checkbox.pack(side=tk.LEFT)

    log_scroll = ttk.Scrollbar(log_frame.body)
    log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
    app.status_text = tk.Text(log_frame.body, height=6, yscrollcommand=log_scroll.set)
    app.status_text.pack(fill=tk.BOTH, expand=True)
    log_scroll.config(command=app.status_text.yview)

    # -- Display --（平时折叠，点击标题栏展开）
    display_frame = CollapsibleSection(parent, "实时画面", collapsed=True, config_manager=app.config_manager, namespace="local_alert")
    display_frame.pack(fill=tk.BOTH, expand=True)

    display_toolbar = ttk.Frame(display_frame.body)
    display_toolbar.pack(fill=tk.X, pady=(0, 4))

    # 正向预览按钮
    app.preview_btn = ttk.Button(
        display_toolbar,
        text="🔍 正向预览 (10秒)",
        command=lambda: _enable_debug_preview(app, reverse=False),
        width=16,
    )
    app.preview_btn.pack(side=tk.LEFT, padx=2)
    app.preview_label = ttk.Label(
        display_toolbar, text="正向预览已关闭", foreground="gray", font=scaled_font(0.85)
    )
    app.preview_label.pack(side=tk.LEFT, padx=4)

    # 反预警预览按钮
    app.reverse_preview_btn = ttk.Button(
        display_toolbar,
        text="🔍 反预警预览 (10秒)",
        command=lambda: _enable_debug_preview(app, reverse=True),
        width=16,
    )
    app.reverse_preview_btn.pack(side=tk.LEFT, padx=2)
    app.reverse_preview_label = ttk.Label(
        display_toolbar, text="反预警预览已关闭", foreground="gray", font=scaled_font(0.85)
    )
    app.reverse_preview_label.pack(side=tk.LEFT, padx=4)

    app.display_canvas = tk.Canvas(display_frame.body, height=150, bg="black")
    app.display_canvas.pack(fill=tk.BOTH, expand=True)


# ── Region selector helpers ────────────────────────────────────────

def _open_region_selector(app, reverse=False):
    """Open the fullscreen region selector, targeting either forward or reverse region."""
    if reverse:
        btn = app.reverse_set_region_btn
        target = "reverse"
    else:
        btn = app.set_region_btn
        target = "forward"

    if btn:
        btn.configure(state="disabled")

    from .selectors import open_region_selector_for
    open_region_selector_for(app, reverse=reverse)

    def reenable():
        if not app.is_monitoring and not app.reverse_is_monitoring:
            if btn:
                btn.configure(state="normal")

    app.root.after(100, reenable)


# ── Public entry point ────────────────────────────────────────────

def setup_ui(app, parent=None):
    from eve_aura.core.design import SUCCESS_GREEN, DANGER_RED, PRIMARY_BLUE
    style = ttk.Style()
    style.configure("Green.TButton", foreground=SUCCESS_GREEN)
    style.configure("Red.TButton", foreground=DANGER_RED)
    style.configure("Blue.TButton", foreground=PRIMARY_BLUE)

    app.topmost_btn = None

    # ── Embedded mode ──
    if parent is not None:
        from eve_aura.ui.scrollable import ScrollableFrame
        wrapper = ScrollableFrame(parent)
        _build_alert_content(wrapper.body, app)
        app._embedded_wrapper = wrapper
        app.region_overlay = RegionOverlayWindow(app, reverse=False)
        app.reverse_region_overlay = RegionOverlayWindow(app, reverse=True)
        log_message(app, "界面初始化完成")
        return

    # ── Standalone mode: Local Alert is a feature window, not a second shell ──
    from eve_aura.ui.scrollable import ScrollableFrame
    alert_frame = ScrollableFrame(app.root)
    alert_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
    _build_alert_content(alert_frame.body, app)

    app.force_quit_btn = tk.Button(
        app.root,
        text="强制退出",
        command=lambda: app.force_quit(),
        width=12,
        fg="red",
        relief=tk.FLAT,
        borderwidth=0,
        highlightthickness=0,
        activeforeground="red",
        cursor="hand2",
    )
    app.force_quit_btn.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=(0, 6))
    app.region_overlay = RegionOverlayWindow(app, reverse=False)
    app.reverse_region_overlay = RegionOverlayWindow(app, reverse=True)
    log_message(app, "界面初始化完成")
