"""Background numeric detection and monitoring runtime for rat helper."""

from __future__ import annotations

import time

import numpy as np

from .count_tracker import CountDropTracker, CountUpdate
from .digit_counter import count_digit_rows


def run_digit_detection(app, frame_bgr) -> dict:
    """Run lightweight row-band detection through horizontal projection.

    A cheap frame signature is computed first so that ticks where the
    captured column is pixel-identical to the previous tick skip the
    entire processing pipeline. Detection itself is pure numpy vector
    operations — no neural network, no subprocess dispatch needed.
    """
    cached = _last_detection_cache.get("result")
    if cached is not None and _signature_matches_parent(frame_bgr):
        return cached

    detection_obj = count_digit_rows(frame_bgr)
    result = {
        "valid": detection_obj.valid,
        "count": detection_obj.count,
        "boxes": list(detection_obj.boxes),
        "polarity": detection_obj.polarity,
        "texts": [],
        "scores": [],
        "error": detection_obj.error,
    }
    _last_detection_cache["result"] = result
    _last_detection_cache["signature"] = _parent_signature(frame_bgr)
    return result


# ── Parent-process frame signature ────────────────────────────────
# Short-circuits the entire detection call when the column is
# pixel-identical to the previous tick.  The same signature is also
# computed inside digit_counter, but checking it here saves the
# function-call + cvtColor overhead on cache hits.
import cv2 as _cv2

_last_detection_cache: dict = {"signature": None, "result": None}


def _parent_signature(frame_bgr) -> np.ndarray | None:
    if frame_bgr is None or frame_bgr.size == 0:
        return None
    try:
        if frame_bgr.ndim == 3:
            gray = _cv2.cvtColor(frame_bgr[:, :, :3], _cv2.COLOR_BGR2GRAY)
        else:
            gray = frame_bgr
        thumb = _cv2.resize(gray, (16, 16), interpolation=_cv2.INTER_NEAREST)
        return (thumb >> 6).astype(np.uint8)
    except Exception:
        return None


def _signature_matches_parent(frame_bgr) -> bool:
    last_sig = _last_detection_cache.get("signature")
    if last_sig is None:
        return False
    new_sig = _parent_signature(frame_bgr)
    if new_sig is None:
        return False
    return not bool(np.count_nonzero(new_sig != last_sig))


def run_monitoring_loop(region) -> None:
    """Capture one region and alert immediately on valid count drops."""
    tracker = _new_tracker(region)
    tracker_config = _tracker_config(region)
    detect_index = 0
    last_log_message = None

    def _log(message: str) -> None:
        callback = getattr(region, "_log_callback", None)
        if callback is not None:
            callback(message)

    while region.is_monitoring:
        try:
            tick_start = time.monotonic()

            if not (region.capture_region and region._enabled):
                region._stop_event.wait(region._interval)
                continue

            current_config = _tracker_config(region)
            if current_config != tracker_config:
                tracker_config = current_config
                tracker = _new_tracker(region)
                _log("数字识别参数已变化，正在重新建立数量基准")

            frame_bgr = region._capture_frame_bgr()
            if frame_bgr is None:
                tracker.observe(None, valid=False)
                region._schedule_status_update("截图失败，保持上次数量", "#aa6600")
                region._stop_event.wait(region._interval)
                continue

            detect_index += 1
            result = run_digit_detection(region.app, frame_bgr)
            raw_count = result["count"]
            detection_valid = result["valid"]
            update = tracker.observe(raw_count, valid=detection_valid)

            if not detection_valid and result.get("error"):
                error_text = f"数字行检测不可用: {result['error']}"
                region._schedule_status_update(error_text, "red")
                if error_text != last_log_message:
                    _log(error_text)
                last_log_message = error_text
                region._stop_event.wait(region._interval)
                continue

            status_text, status_color, log_message = _describe_update(
                update,
                expected_count=region._expected_count,
            )
            region._schedule_status_update(status_text, status_color)

            if log_message is not None and log_message != last_log_message:
                _log(f"第{detect_index}次检测 {log_message}")
            last_log_message = log_message

            if update.decreased:
                region.app.audio_service.play_beep_async(
                    f"region-count-drop-{region.name}-{update.previous_count}-"
                    f"{update.confirmed_count}"
                )

            current_time = time.monotonic()
            preview = getattr(region.app, "preview_enabled", False)
            if (
                preview
                and current_time - region._last_ui_update_ts
                >= region.ui_refresh_interval
                and region.display_canvas is not None
            ):
                pil_img, width, height = region.prepare_display_image(
                    frame_bgr,
                )
                ui_dispatcher = getattr(region.app, "ui_dispatcher", None)
                if ui_dispatcher is not None:
                    ui_dispatcher.schedule_display_update(
                        region.update_display,
                        pil_img,
                        width,
                        height,
                    )
                else:
                    region.app.root.after(
                        0,
                        region.update_display,
                        pil_img,
                        width,
                        height,
                    )
                region._last_ui_update_ts = current_time

            # Deadline-aware scheduling: subtract the time this tick's
            # work already took from the configured interval so the
            # effective tick period stays close to ``_interval``
            # regardless of how long OCR ran. Floor the wait at a small
            # positive value so a slow tick still yields the thread.
            elapsed = time.monotonic() - tick_start
            wait_time = max(0.05, region._interval - elapsed)
            region._stop_event.wait(wait_time)
        except Exception as exc:
            _log(f"数字监控出错: {exc}")
            region._schedule_status_update("监控出错，稍后重试", "red")
            region._stop_event.wait(1)

    region.app.screen_capture.close_current_thread()


def _tracker_config(region) -> int:
    return int(region._expected_count)


def _new_tracker(region) -> CountDropTracker:
    return CountDropTracker(
        expected_count=region._expected_count,
    )


def _describe_update(
    update: CountUpdate,
    *,
    expected_count: int,
) -> tuple[str, str, str | None]:
    if not update.valid:
        if update.observed_count is not None and update.observed_count > expected_count:
            text = f"识别到 {update.observed_count}，超过理论数量 {expected_count}，已忽略"
        else:
            text = "识别失败，保持上次数量"
        return text, "#aa6600", text

    if update.changed:
        if update.previous_count is None:
            text = f"已建立基准：{update.confirmed_count} / {expected_count}"
            return text, "#0066cc", text
        if update.decreased:
            text = (
                f"数量减少：{update.previous_count} → {update.confirmed_count}"
                f"（减少 {update.decrease_by}）"
            )
            return text, "red", f"🔔 {text}，触发提醒"
        text = f"数量增加：{update.previous_count} → {update.confirmed_count}"
        return text, "#0066cc", text

    if update.confirmed_count is None:
        return f"等待建立基准：{update.observed_count} / {expected_count}", "#666666", None

    return f"当前数量：{update.confirmed_count} / {expected_count}", "green", None
