"""Background detection and monitoring runtime for rat-helper regions."""

from __future__ import annotations

import time

import numpy as np

from .image_processor import count_black_pixels


def run_black_detection(app, frame_bgr, return_mask: bool = False) -> dict:
    """Run black-pixel detection through the injected process pool or inline."""
    pool = getattr(app, "process_pool", None)
    if pool is not None:
        try:
            from .worker import detect_black_pixels_shm

            future = pool.submit_array(
                detect_black_pixels_shm,
                np.ascontiguousarray(frame_bgr),
                black_color_threshold=30,
                return_mask=return_mask,
            )
            result = future.result(timeout=5.0)
            if "error" not in result:
                result.setdefault("black_count", 0)
                result.setdefault("total_pixels", 0)
                result.setdefault("black_ratio", 0.0)
                if return_mask and "mask_bgr" not in result:
                    result["mask_bgr"] = None
                return result
        except Exception:
            pass

    if return_mask:
        black_count, total_pixels, black_ratio, mask_bgr = count_black_pixels(
            frame_bgr, return_mask=True
        )
        return {
            "black_count": black_count,
            "total_pixels": total_pixels,
            "black_ratio": black_ratio,
            "mask_bgr": mask_bgr,
        }
    black_count, total_pixels, black_ratio = count_black_pixels(frame_bgr)
    return {
        "black_count": black_count,
        "total_pixels": total_pixels,
        "black_ratio": black_ratio,
    }


def run_monitoring_loop(region) -> None:
    """Execute one region's capture, detection, alert, and preview loop."""
    last_alert_time = 0.0
    alert_cooldown = 3.0
    alert_count = 0
    last_matched_range = None
    detect_index = 0

    def _log(message: str) -> None:
        callback = getattr(region, "_log_callback", None)
        if callback is not None:
            callback(message)

    while region.is_monitoring:
        try:
            if not (region.capture_region and region._enabled):
                region._stop_event.wait(region._interval)
                continue

            frame_bgr = region._capture_frame_bgr()
            if frame_bgr is None:
                region._stop_event.wait(region._interval)
                continue

            detect_index += 1
            preview = getattr(region.app, "preview_enabled", False)
            need_mask = preview and region._preview_white
            result = run_black_detection(
                region.app,
                frame_bgr,
                return_mask=need_mask,
            )
            black_count = result["black_count"]
            total_pixels = result["total_pixels"]
            black_ratio = result["black_ratio"]
            mask_bgr = result.get("mask_bgr")

            current_time = time.time()
            region_area = (
                region.capture_region[2] * region.capture_region[3]
                if region.capture_region
                else total_pixels
            )
            status_text = f"黑度: {black_ratio}% ({black_count}/{region_area})"

            matched_range = None
            for lower, upper in region._blackness_ranges:
                if lower <= black_ratio <= upper:
                    matched_range = (lower, upper)
                    break

            range_text = ""
            if matched_range is not None:
                range_text = f" [范围{matched_range[0]:.0f}%-{matched_range[1]:.0f}%]"

            if (
                matched_range is not None
                and last_matched_range is not None
                and matched_range != last_matched_range
            ):
                old_mid = (last_matched_range[0] + last_matched_range[1]) / 2
                new_mid = (matched_range[0] + matched_range[1]) / 2
                if new_mid > old_mid:
                    _log(
                        f"🔄 黑度上升 [{last_matched_range[0]:.0f}%-"
                        f"{last_matched_range[1]:.0f}%] → "
                        f"[{matched_range[0]:.0f}%-{matched_range[1]:.0f}%]，"
                        f"触发提醒"
                    )
                    region.app.audio_service.play_beep_async(
                        f"region-rise-{region.name}"
                    )
                    alert_count = 1
                    last_alert_time = current_time
                else:
                    _log(
                        f"⬇ 黑度下降 [{last_matched_range[0]:.0f}%-"
                        f"{last_matched_range[1]:.0f}%] → "
                        f"[{matched_range[0]:.0f}%-{matched_range[1]:.0f}%]，"
                        f"不触发提醒"
                    )

            if matched_range is not None:
                last_matched_range = matched_range

            if matched_range is not None:
                if alert_count >= region._alert_count:
                    log_status = f"🔇 已达提醒上限({alert_count}/{region._alert_count})，静默"
                    status_label = (
                        f"⚠ 静默 ({alert_count}/{region._alert_count}): "
                        f"{status_text}{range_text}"
                    )
                    status_color = "#888888"
                elif current_time - last_alert_time <= alert_cooldown:
                    log_status = "⏳ 处于范围内，冷却中"
                    status_label = (
                        f"⚠ 警报 ({alert_count + 1}/{region._alert_count}): "
                        f"{status_text}{range_text}"
                    )
                    status_color = "red"
                else:
                    alert_count += 1
                    last_alert_time = current_time
                    log_status = f"🔔 触发警报 ({alert_count}/{region._alert_count})"
                    status_label = (
                        f"🔔 触发 ({alert_count}/{region._alert_count}): "
                        f"{status_text}{range_text}"
                    )
                    status_color = "orange"
                    region.app.audio_service.play_beep_async(
                        f"region-trigger-{region.name}"
                    )
            elif alert_count > 0:
                log_status = f"⚠ 离开范围（已提醒{alert_count}次，计数保持）"
                status_label = f"⚠ 离开范围: {status_text}"
                status_color = "#888888"
            else:
                log_status = "✓ 正常"
                status_label = f"✓ 正常: {status_text}"
                status_color = "green"

            _log(f"第{detect_index}次检测 {status_text}{range_text} | {log_status}")
            region._schedule_status_update(status_label, status_color)

            if (
                preview
                and current_time - region._last_ui_update_ts
                >= region.ui_refresh_interval
            ):
                if region.display_canvas is not None:
                    mask_arg = mask_bgr if region._preview_white else None
                    pil_img, width, height = region.prepare_display_image(
                        frame_bgr,
                        mask_arg,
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

            region._stop_event.wait(region._interval)
        except Exception as exc:
            print(f"{region.name}监控循环出错: {exc}")
            _log(f"监控出错: {exc}")
            region._stop_event.wait(1)

    region.app.screen_capture.close_current_thread()
