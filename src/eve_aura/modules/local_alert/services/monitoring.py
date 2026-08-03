import time
import numpy as np
import cv2

from .detection import _ensure_mask_buffers, count_red_pixels_only, LOWER_RED1, UPPER_RED1, LOWER_RED2, UPPER_RED2
from .alerts import trigger_alert, trigger_reverse_alert

# ── Red-pixel detection dispatcher ─────────────────────────────────

def _run_red_detection(app, frame_bgr: np.ndarray, processing_scale: float) -> int:
    """Run the red-pixel detection pipeline, offloading to ProcessPool when available.

    On Windows the ``spawn``-context ProcessPool executes
    :func:`~eve_aura.modules.local_alert.services.worker.detect_red_pixels_shm`
    in a **separate Python process**, bypassing the GIL.  Frame data is
    shipped via ``multiprocessing.shared_memory`` so each call avoids
    re-pickling the (potentially multi-MB) BGR ndarray.  When the pool
    is unavailable (embedded mode, frozen onefile, or worker crash) we
    fall back to in-thread processing with the pre-allocated mask buffers.
    """
    pool = getattr(app, "process_pool", None)

    # -- try ProcessPool first (shared-memory fast path) --
    if pool is not None:
        try:
            from .worker import detect_red_pixels_shm
            future = pool.submit_array(
                detect_red_pixels_shm,
                np.ascontiguousarray(frame_bgr),
                processing_scale=processing_scale,
            )
            result = future.result(timeout=5.0)
            if "error" not in result:
                return result["red_count"]
        except Exception:
            # Any worker failure falls through to inline detection.
            pass

    # -- inline fallback (retains buffer-reuse optimisation) --
    if processing_scale and 0.0 < processing_scale < 1.0:
        proc_img = cv2.resize(
            frame_bgr, (0, 0),
            fx=processing_scale, fy=processing_scale,
            interpolation=cv2.INTER_AREA,
        )
    else:
        proc_img = frame_bgr

    h2, w2 = proc_img.shape[:2]
    buf = _ensure_mask_buffers(app, h2, w2)
    hsv = cv2.cvtColor(proc_img, cv2.COLOR_BGR2HSV)
    if buf is not None:
        cv2.inRange(hsv, LOWER_RED1, UPPER_RED1, dst=buf["mask1"])
        cv2.inRange(hsv, LOWER_RED2, UPPER_RED2, dst=buf["mask2"])
        cv2.bitwise_or(buf["mask1"], buf["mask2"], dst=buf["mask1"])
        return int(cv2.countNonZero(buf["mask1"]))
    else:
        return count_red_pixels_only(proc_img)


# ── Forward monitoring loop ──────────────────────────────────────

def forward_monitoring_loop(app, runner):
    """正向预警监控循环 — 红色像素 >= 阈值时触发警报。

    Runs on a background daemon thread.
    Uses ``app.capture_region``, unaffected by reverse monitoring.
    """
    app.audio_service.initialize()

    while runner.should_run:

        with app.state_lock:
            if not app.is_monitoring:
                break
            capture_region = app.capture_region
            processing_scale = getattr(app, "processing_scale", 0.5)
            red_threshold = app.red_pixel_threshold
            check_interval = app.check_interval
            preview_enabled = getattr(app, "preview_enabled", False)
            ui_refresh_interval = getattr(app, "ui_refresh_interval", 0.2)

        try:
            if capture_region:
                x, y, w, h = capture_region

                # ── screenshot ──
                screenshot_cv = app.screen_capture.grab(x, y, w, h)
                if screenshot_cv is None:
                    raise RuntimeError("屏幕截图失败")

                # ── UI preview (uses full-res frame, before downscale) ──
                if preview_enabled:
                    now_ts = time.monotonic()
                    last_ui = getattr(app, "_last_ui_update_ts", 0.0)
                    if now_ts - last_ui >= ui_refresh_interval:
                        from ..ui.display import prepare_display_image
                        pil_img, nw, nh = prepare_display_image(app, screenshot_cv)
                        ui_dispatcher = getattr(app, "ui_dispatcher", None)
                        if ui_dispatcher is not None:
                            ui_dispatcher.schedule_display_update(app.update_display, pil_img, nw, nh)
                        else:
                            app.root.after(0, app.update_display, pil_img, nw, nh)
                        app._last_ui_update_ts = now_ts

                # ── red-pixel detection (offloaded to ProcessPool when available) ──
                red_count = _run_red_detection(app, screenshot_cv, processing_scale)

                # ── fire alerts ──
                if red_count >= red_threshold:
                    detection = {
                        "type": "red_only",
                        "red_count": red_count,
                        "red_threshold": red_threshold,
                        "mode": "normal",
                    }
                    trigger_alert(app, detection)

                    if (
                        getattr(app, "auto_reverse_on_alert_var", None) is not None
                        and app.auto_reverse_on_alert_var.get()
                    ):
                        with app.state_lock:
                            already_running = app.reverse_is_monitoring
                        if not already_running:
                            try:
                                app.root.after(0, app.toggle_reverse_monitoring)
                                app.log_message("自动开启反预警（由正向预警触发）")
                            except Exception as e:
                                app.log_message(f"自动开启反预警失败: {e}")

            if runner.wait(check_interval):
                break

        except Exception as e:
            try:
                app.log_message(f"正向监控出错: {str(e)}")
            except Exception:
                print(f"[DEBUG] 正向监控出错: {e}")
            runner.wait(1)

    app.screen_capture.close_current_thread()


# ── Reverse monitoring loop ──────────────────────────────────────

def reverse_monitoring_loop(app, runner):
    """反预警监控循环 — 红色像素 < 阈值持续 N 秒后触发警报，随后自动停止。

    Runs on a background daemon thread.
    Uses ``app.reverse_capture_region``, completely independent of forward monitoring.
    """
    app.audio_service.initialize()

    stable_counter = 0.0
    _last_ui_update_ts = 0.0

    while runner.should_run:

        with app.state_lock:
            if not app.reverse_is_monitoring:
                break
            capture_region = app.reverse_capture_region
            red_threshold = app.red_pixel_threshold
            check_interval = app.check_interval
            reverse_alert_stable_time = app.reverse_alert_stable_time
            reverse_preview = getattr(app, "reverse_preview_enabled", False)
            ui_refresh_interval = getattr(app, "ui_refresh_interval", 0.2)

        try:
            if capture_region:
                x, y, w, h = capture_region

                # ── screenshot ──
                screenshot_cv = app.screen_capture.grab(x, y, w, h)
                if screenshot_cv is None:
                    raise RuntimeError("屏幕截图失败")

                # ── reverse preview rendering ──
                if reverse_preview:
                    now_ts = time.monotonic()
                    if now_ts - _last_ui_update_ts >= ui_refresh_interval:
                        from ..ui.display import prepare_display_image
                        pil_img, nw, nh = prepare_display_image(app, screenshot_cv)
                        ui_dispatcher = getattr(app, "ui_dispatcher", None)
                        if ui_dispatcher is not None:
                            ui_dispatcher.schedule_display_update(app.update_display, pil_img, nw, nh)
                        else:
                            app.root.after(0, app.update_display, pil_img, nw, nh)
                        _last_ui_update_ts = now_ts

                # ── red-pixel detection (offloaded to ProcessPool when available) ──
                # Reverse always uses 0.5 scale (hard-coded in the original).
                red_count = _run_red_detection(app, screenshot_cv, 0.5)

                # ── stable-state logic ──
                # 当正向预警仍处于报警窗口期时：暂停累计 stable_counter
                # （保持当前值，既不增加也不清零），且不进入触发步骤。
                import time as _time
                forward_alert_active = (
                    _time.monotonic() < getattr(app, "forward_alert_until_ts", 0.0)
                )

                if forward_alert_active:
                    # 跳过累加，保持当前 stable_counter
                    pass
                elif red_count < red_threshold:
                    stable_counter += check_interval
                    if stable_counter >= reverse_alert_stable_time:
                        # 再次校验：即便已满足稳定时长，若仍处于预警状态
                        # 也仅记录日志并跳过触发，不清零计数器。
                        if _time.monotonic() < getattr(app, "forward_alert_until_ts", 0.0):
                            app.log_message(
                                "正向预警尚未结束，跳过本次反预警触发"
                            )
                        else:
                            detection = {
                                "type": "red_reverse",
                                "red_count": red_count,
                                "red_threshold": red_threshold,
                                "stable_time": reverse_alert_stable_time,
                                "mode": "reverse",
                            }
                            trigger_reverse_alert(app, detection)
                            # 反预警触发后自动停止
                            _stop_reverse(app)
                            break
                else:
                    stable_counter = 0.0

            if runner.wait(check_interval):
                break

        except Exception as e:
            try:
                app.log_message(f"反预警监控出错: {str(e)}")
            except Exception:
                print(f"[DEBUG] 反预警监控出错: {e}")
            runner.wait(1)

    app.screen_capture.close_current_thread()


def _stop_reverse(app):
    """Stop reverse monitoring from within the reverse thread."""
    with app.state_lock:
        app.reverse_is_monitoring = False

    from eve_aura.utils.safe import safe_call, safe_configure

    # Batch all cosmetic updates into a single idle-priority callback
    # so we don't flood the Tk event queue with three separate after(0)
    # calls from a background thread.
    def _apply_reverse_stop_ui():
        safe_configure(app.pause_btn, text="来白反预警", style="Green.TButton")
        if hasattr(app, "reverse_set_region_btn") and app.reverse_set_region_btn:
            safe_configure(app.reverse_set_region_btn, state="normal")
        if hasattr(app, "reverse_region_overlay"):
            safe_call(app.reverse_region_overlay.hide)

    ui_dispatcher = getattr(app, "ui_dispatcher", None)
    if ui_dispatcher is not None:
        ui_dispatcher.schedule_idle_update(_apply_reverse_stop_ui)
    else:
        app.root.after(0, _apply_reverse_stop_ui)
