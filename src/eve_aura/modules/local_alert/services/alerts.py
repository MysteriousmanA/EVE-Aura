from eve_aura.core.events import Events
from eve_aura.utils.safe import safe_call, safe_configure


def show_alert_notification(app, message: str) -> bool:
    def _try_toast():
        from win10toast import ToastNotifier

        toaster = ToastNotifier()
        toaster.show_toast("EVE 本地预警", message, duration=3, threaded=True)
        return True

    if safe_call(_try_toast):
        return True

    def _flash_title():
        original_title = app.root.title()
        ui_dispatcher = getattr(app, "ui_dispatcher", None)

        def _flash_step(step: int = 0) -> None:
            if step >= 7:  # 6 alternations + restore original
                return
            new_title = "⚠️ 警报!" if step % 2 == 0 else original_title
            # Route through shell when available so the idle-priority
            # dispatch doesn't compete with ongoing window drag/resize.
            if ui_dispatcher is not None:
                ui_dispatcher.schedule_idle_update(app.root.title, new_title)
            else:
                app.root.after(0, app.root.title, new_title)
            app.root.after(500, lambda s=step + 1: _flash_step(s))

        _flash_step(0)
        return True

    return bool(safe_call(_flash_title))


def trigger_alert(app, detection):
    """Called from the monitoring thread. Reads shared state under state_lock."""
    alert_message = (
        f"警报: 检测到红色区域! 红色像素: {detection['red_count']}, "
        f"阈值: {detection['red_threshold']}"
    )
    app.log_message(alert_message)

    # 进入"预警状态"窗口 — 反预警在该窗口内不会进入监控+提醒的步骤。
    # 时长复用 reverse_alert_duration（与反预警自身的提醒时长一致）。
    import time
    with app.state_lock:
        duration = app.reverse_alert_duration
    try:
        app.forward_alert_until_ts = time.monotonic() + float(duration)
    except Exception:
        app.forward_alert_until_ts = 0.0

    # Notify other modules (e.g. music player) to yield for the alert window.
    try:
        event_bus = getattr(app, "event_bus", None)
        if event_bus is not None:
            event_bus.publish(Events.LOCAL_ALERT_TRIGGERED, duration=float(duration))
    except Exception:
        pass

    # Read display-related state under lock
    with app.state_lock:
        popup_enabled = app.alert_popup_window_enabled
        is_hidden = app.is_hidden

    if popup_enabled and is_hidden:
        app.root.after(0, app.show_window)
        app.log_message("检测到预警，已弹出主窗口")

    sound_played = app.audio_service.play_alert()

    if not sound_played:
        app.log_message("所有音频方法失败，使用视觉通知")
        notification_shown = show_alert_notification(app, alert_message)
        if not notification_shown:
            app.log_message("所有警报方法都失败了")


def trigger_reverse_alert(app, detection):
    """Called from the reverse monitoring thread. Alerts then stops."""
    alert_message = (
        f"来白反预警触发: 红色像素 {detection['red_count']} < 阈值 "
        f"{detection['red_threshold']} (稳定 {detection['stable_time']}s)"
    )
    app.log_message(alert_message)

    with app.state_lock:
        popup_enabled = app.alert_popup_window_enabled
        is_hidden = app.is_hidden
        duration = app.reverse_alert_duration

    if popup_enabled and is_hidden:
        app.root.after(0, app.show_window)
        app.log_message("检测到来白反预警，已弹出主窗口")

    app.log_message(f"来白反预警提示，持续 {duration} 秒，之后自动停止")
    sound_played = app.audio_service.play_continuous(
        duration,
        stop_check=lambda: getattr(app, "user_initiated_exit", False),
    )

    if not sound_played:
        app.log_message("来白反预警音频播放失败，尝试备用方法")
        sound_played = app.audio_service.play_fallback()

    if not sound_played:
        app.log_message("所有来白反预警音频方法失败，使用视觉通知")
        notification_shown = show_alert_notification(app, alert_message)
        if not notification_shown:
            app.log_message("所有来白反预警方法都失败了")

    app.log_message("反预警触发完成，反预警监控已停止")
