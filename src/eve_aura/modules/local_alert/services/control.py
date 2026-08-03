from tkinter import messagebox
from ..config import manager as config_manager
from .monitoring import forward_monitoring_loop, reverse_monitoring_loop
from eve_aura.services.concurrency import TaskRunner
from eve_aura.utils.safe import safe_call, safe_configure


def _make_forward_runner(app):
    """Create the sole cancellation owner for forward monitoring."""
    def _runner_target(runner: TaskRunner):
        forward_monitoring_loop(app, runner)

    return TaskRunner(target=_runner_target, name="local-alert-forward")


def _make_reverse_runner(app):
    def _runner_target(runner: TaskRunner):
        reverse_monitoring_loop(app, runner)

    return TaskRunner(target=_runner_target, name="local-alert-reverse")


def force_quit(app):
    """Force quit application — acquires state_lock for all state mutations."""
    app.user_initiated_exit = True

    with app.state_lock:
        app.is_monitoring = False
        app.reverse_is_monitoring = False

    # TaskRunner is the sole cancellation source for both loops.
    runner_fwd = getattr(app, "monitoring_thread", None)
    if runner_fwd is not None:
        safe_call(runner_fwd.stop, timeout=3.0)

    runner_rev = getattr(app, "reverse_monitoring_thread", None)
    if runner_rev is not None:
        safe_call(runner_rev.stop, timeout=3.0)

    # Stop and join the tray thread (which runs pystray.icon.run()).
    try:
        from ..ui.tray import _stop_tray
        _stop_tray(app)
    except Exception:
        if app.tray_icon:
            safe_call(app.tray_icon.stop)

    if getattr(app, "_owns_audio_service", False):
        app.audio_service.shutdown()
    if getattr(app, "_owns_screen_capture", False):
        app.screen_capture.close()

    safe_call(app.root.destroy)


def toggle_reverse_monitoring(app):
    """启动 / 停止反预警监控（独立于正向预警）。"""
    if app.reverse_is_monitoring:
        # ── 手动停止反预警 ──
        with app.state_lock:
            app.reverse_is_monitoring = False

        safe_configure(app.pause_btn, text="来白反预警", style="Green.TButton")
        app.log_message("反预警已手动停止")

        if hasattr(app, "reverse_region_overlay"):
            safe_call(app.reverse_region_overlay.hide)

        runner = app.reverse_monitoring_thread
        if runner is not None:
            safe_call(runner.stop, timeout=5.0)
        return

    # ── 启动反预警 ──
    if not getattr(app, "reverse_capture_region", None):
        messagebox.showwarning("警告", "请先设置反预警监控区域")
        return

    # 同步参数
    try:
        app.reverse_alert_duration = app.reverse_alert_duration_var.get()
        app.reverse_alert_stable_time = app.reverse_alert_stable_time_var.get()
        config_manager.save_parameters_to_cache(app)
    except Exception as e:
        app.log_message(f"更新反预警参数时出错: {e}")
        return

    # 确保之前的反预警线程已退出
    prev_runner = getattr(app, "reverse_monitoring_thread", None)
    if prev_runner is not None and prev_runner.is_alive():
        with app.state_lock:
            app.reverse_is_monitoring = False
        safe_call(prev_runner.stop, timeout=5.0)
        if prev_runner.is_alive():
            app.log_message("无法停止之前的反预警线程，请稍后重试")
            return

    with app.state_lock:
        app.reverse_is_monitoring = True

    if not app.audio_service.initialize():
        app.log_message("音频初始化失败，反预警将无声音警报")

    safe_configure(app.pause_btn, text="停止反预警", style="Red.TButton")

    # 禁用反预警区域选择按钮
    for attr in ("reverse_set_region_btn",):
        btn = getattr(app, attr, None)
        if btn:
            safe_configure(btn, state="disabled")

    try:
        app.reverse_monitoring_thread = _make_reverse_runner(app)
        app.reverse_monitoring_thread.start()
    except Exception as e:
        app.log_message(f"启动反预警线程失败: {e}")
        with app.state_lock:
            app.reverse_is_monitoring = False
        safe_configure(app.pause_btn, text="来白反预警", style="Green.TButton")
        return

    if hasattr(app, "reverse_region_overlay") and app.show_reverse_overlay_var.get():
        safe_call(app.reverse_region_overlay.show, "reverse")

    app.log_message("反预警监控已启动")


def toggle_monitoring(app):
    """Start or stop the forward monitoring thread.

    All shared-state mutations are protected by ``app.state_lock``.
    Before starting a new thread we ensure any previous thread has
    fully exited (join with a generous timeout).
    """
    if not app.capture_region:
        messagebox.showwarning("警告", "请先设置正向预警捕捉区域")
        return

    if not app.is_monitoring:
        # ── Ensure any previous thread is fully stopped ────────────
        prev_runner = getattr(app, "monitoring_thread", None)
        if prev_runner is not None and prev_runner.is_alive():
            with app.state_lock:
                app.is_monitoring = False
            safe_call(prev_runner.stop, timeout=5.0)
            if prev_runner.is_alive():
                app.log_message("无法停止之前的监控线程，请稍后重试")
                return

        # ── Update all shared state under lock ─────────────────────
        with app.state_lock:
            app.is_monitoring = True

        safe_configure(app.toggle_btn, text="停止预警", fg="red", activeforeground="red")

        if not app.audio_service.initialize():
            app.log_message("音频初始化失败，将继续运行但无声音警报")

        for attr in ("set_region_btn", "text_set_btn", "manual_set_region_btn"):
            btn = getattr(app, attr, None)
            if btn:
                safe_configure(btn, state="disabled")

        # ── Sync tk vars → plain attrs (UI thread only, no lock needed) ──
        try:
            app.check_interval = app.interval_var.get()
            app.red_pixel_threshold = app.red_threshold_var.get()
            app.alert_popup_window_enabled = app.alert_popup_window_var.get()
            config_manager.save_parameters_to_cache(app)
        except Exception as e:
            app.log_message(f"更新参数时出错: {str(e)}")
            with app.state_lock:
                app.is_monitoring = False
            safe_configure(app.toggle_btn, text="开始预警", fg="green", activeforeground="green")
            return

        # ── Launch the monitoring thread ───────────────────────────
        try:
            app.monitoring_thread = _make_forward_runner(app)
            app.monitoring_thread.start()
        except Exception as e:
            app.log_message(f"启动监控线程失败: {str(e)}")
            with app.state_lock:
                app.is_monitoring = False
            safe_configure(app.toggle_btn, text="开始预警", fg="green", activeforeground="green")
            return

        if hasattr(app, "region_overlay") and app.show_region_overlay_var.get():
            safe_call(app.region_overlay.show, "normal")

        if app.is_hidden and app.tray_icon:
            try:
                from ..ui.tray import create_tray_icon, _stop_tray
                from eve_aura.services.concurrency import TaskRunner
                _stop_tray(app)
                app.tray_icon = create_tray_icon(app)
                app.tray_thread = TaskRunner(
                    target=lambda _runner: app.tray_icon.run(),
                    name="tray-icon",
                )
                app.tray_thread.start()
            except Exception as e:
                app.log_message(f"更新系统托盘图标时出错: {str(e)}")

    else:
        # ── Stop monitoring ────────────────────────────────────────
        with app.state_lock:
            app.is_monitoring = False

        safe_configure(app.toggle_btn, text="开始预警", fg="green", activeforeground="green")

        for attr in ("set_region_btn", "text_set_btn", "manual_set_region_btn"):
            btn = getattr(app, attr, None)
            if btn:
                safe_configure(btn, state="normal")

        if hasattr(app, "region_overlay"):
            safe_call(app.region_overlay.hide)

        prev_runner = getattr(app, "monitoring_thread", None)
        if prev_runner is not None and prev_runner.is_alive():
            safe_call(prev_runner.stop, timeout=5.0)
