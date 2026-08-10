# -*- coding: utf-8 -*-
import json
import os
import re
import tkinter as tk
from tkinter import messagebox
from .paths import get_cache_dir
from eve_aura.utils.safe import safe_call


PARAMS_CACHE_FILE = "ParameterCache.json"
LEGACY_PARAMS_FILE = "ParameterCache.txt"


def _get_cache_path(app):
    return os.path.join(get_cache_dir(app), PARAMS_CACHE_FILE)


def _get_legacy_path(app):
    return os.path.join(get_cache_dir(app), LEGACY_PARAMS_FILE)


def _parse_bool(text):
    val = text.strip().lower()
    return val in ["true", "1", "yes", "on", "是", "开启", "开"]


def _extract_number(text):
    match = re.search(r"(-?\d+(?:\.\d+)?)", text)
    if not match:
        return None
    num = match.group(1)
    return float(num) if "." in num else int(num)


def _migrate_legacy_txt(app):
    legacy_path = _get_legacy_path(app)
    if not os.path.exists(legacy_path):
        return None

    try:
        with open(legacy_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception:
        return None

    result = {}
    order_keys = [
        "check_interval",
        "red_pixel_threshold",
        "alert_popup_window_enabled",
        "reverse_alert_duration",
        "reverse_alert_stable_time",
        "minimize_to_tray_enabled",
        "show_log_enabled",
        "show_region_overlay",
        "show_reverse_overlay",
    ]
    order_index = 0

    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        key = None
        if any(k in line for k in ["检测间隔", "间隔", "interval"]):
            key = "check_interval"
        elif any(k in line for k in ["红色阈值", "红色", "red"]):
            key = "red_pixel_threshold"
        elif any(k in line for k in ["预警时弹出窗口", "弹出窗口", "popup"]):
            key = "alert_popup_window_enabled"
        elif any(k in line for k in ["蓝白保持时间", "保持时间", "reverse_duration"]):
            key = "reverse_alert_duration"
        elif any(k in line for k in ["蓝白稳定时间", "稳定时间", "reverse_stable"]):
            key = "reverse_alert_stable_time"
        elif any(k in line for k in ["最小化到托盘", "托盘", "minimize"]):
            key = "minimize_to_tray_enabled"
        elif any(k in line for k in ["显示日志", "日志", "show_log"]):
            key = "show_log_enabled"
        elif any(k in line for k in ["显示区域框", "区域框", "overlay"]):
            key = "show_region_overlay"

        if key is None:
            if order_index < len(order_keys) and ":" in line:
                key = order_keys[order_index]
                order_index += 1
            else:
                continue

        if key in [
            "alert_popup_window_enabled",
            "minimize_to_tray_enabled",
            "show_log_enabled",
            "show_region_overlay",
            "show_reverse_overlay",
        ]:
            value_text = line.split(":", 1)[-1]
            result[key] = _parse_bool(value_text)
        else:
            num = _extract_number(line)
            if num is None:
                continue
            result[key] = num

    if not result:
        return None

    def _write_migrated():
        with open(_get_cache_path(app), "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

    safe_call(_write_migrated)

    return result


def _default_params(app):
    return {
        "check_interval": getattr(app, "check_interval", 0.5),
        "red_pixel_threshold": getattr(app, "red_pixel_threshold", 3),
        "alert_popup_window_enabled": getattr(app, "alert_popup_window_enabled", True),
        "reverse_alert_duration": getattr(app, "reverse_alert_duration", 5),
        "reverse_alert_stable_time": getattr(app, "reverse_alert_stable_time", 3),
        "monitor_index": int(getattr(app, "monitor_index", 0)),
        "monitor_id": getattr(app, "monitor_id", None),
        "minimize_to_tray_enabled": bool(getattr(app, "minimize_to_tray_enabled", tk.BooleanVar(value=False)).get()),
        "show_log_enabled": bool(getattr(app, "show_log_enabled", tk.BooleanVar(value=True)).get()),
        "show_region_overlay": bool(getattr(app, "show_region_overlay_var", tk.BooleanVar(value=False)).get()),
        "show_reverse_overlay": bool(getattr(app, "show_reverse_overlay_var", tk.BooleanVar(value=False)).get()),
        "auto_reverse_on_alert": bool(getattr(app, "auto_reverse_on_alert_var", tk.BooleanVar(value=False)).get()),
    }


def load_parameters_from_cache(app):
    cache_path = _get_cache_path(app)
    if not os.path.exists(cache_path):
        data = _migrate_legacy_txt(app)
        if data is None:
            return
    else:
        data = None

    try:
        if data is None:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
    except Exception as e:
        app.log_message(f"加载参数缓存文件出错: {str(e)}")
        return

    try:
        if isinstance(data, dict):
            app.check_interval = float(data.get("check_interval", app.check_interval))
            app.red_pixel_threshold = int(data.get("red_pixel_threshold", app.red_pixel_threshold))
            app.alert_popup_window_enabled = bool(data.get("alert_popup_window_enabled", app.alert_popup_window_enabled))
            app.reverse_alert_duration = int(data.get("reverse_alert_duration", app.reverse_alert_duration))
            app.reverse_alert_stable_time = int(data.get("reverse_alert_stable_time", app.reverse_alert_stable_time))
            app.monitor_index = int(data.get("monitor_index", app.monitor_index))
            app.monitor_id = data.get("monitor_id") or None

            app.minimize_to_tray_enabled.set(bool(data.get("minimize_to_tray_enabled", app.minimize_to_tray_enabled.get())))
            app.show_log_enabled.set(bool(data.get("show_log_enabled", app.show_log_enabled.get())))
            app.show_region_overlay_var.set(bool(data.get("show_region_overlay", app.show_region_overlay_var.get())))
            app.show_reverse_overlay_var.set(bool(data.get("show_reverse_overlay", app.show_reverse_overlay_var.get())))
            app.auto_reverse_on_alert_var.set(bool(data.get("auto_reverse_on_alert", app.auto_reverse_on_alert_var.get())))

        app.interval_var.set(app.check_interval)
        app.red_threshold_var.set(app.red_pixel_threshold)
        app.alert_popup_window_var.set(app.alert_popup_window_enabled)
        app.reverse_alert_duration_var.set(app.reverse_alert_duration)
        app.reverse_alert_stable_time_var.set(app.reverse_alert_stable_time)

        if hasattr(app, "interval_entry"):
            app.interval_entry.delete(0, tk.END)
            app.interval_entry.insert(0, f"{app.check_interval:.1f}")
        if hasattr(app, "red_threshold_entry"):
            app.red_threshold_entry.delete(0, tk.END)
            app.red_threshold_entry.insert(0, f"{app.red_pixel_threshold}")
        if hasattr(app, "reverse_alert_duration_entry"):
            app.reverse_alert_duration_entry.delete(0, tk.END)
            app.reverse_alert_duration_entry.insert(0, f"{app.reverse_alert_duration}")
        if hasattr(app, "reverse_alert_stable_time_entry"):
            app.reverse_alert_stable_time_entry.delete(0, tk.END)
            app.reverse_alert_stable_time_entry.insert(0, f"{app.reverse_alert_stable_time}")

        if hasattr(app, "monitor_combo"):
            values = app.monitor_combo.cget("values")
            if values:
                try:
                    from ..ui.selectors import resolve_monitor_index
                    combo_index = resolve_monitor_index(app)
                except Exception:
                    combo_index = app.monitor_index
                app.monitor_combo.current(min(combo_index, len(values) - 1))

        if hasattr(app, "tray_checkbox"):
            app.tray_checkbox.state(["!alternate"])
            app.tray_checkbox.state([
                "selected" if app.minimize_to_tray_enabled.get() else "!selected"
            ])
        if hasattr(app, "alert_popup_checkbox"):
            app.alert_popup_checkbox.state(["!alternate"])
            app.alert_popup_checkbox.state([
                "selected" if app.alert_popup_window_enabled else "!selected"
            ])

        app.log_message("已从缓存文件加载参数设置")
    except Exception as e:
        app.log_message(f"应用参数缓存时出错: {str(e)}")


def save_parameters_to_cache(app):
    cache_path = _get_cache_path(app)
    try:
        data = _default_params(app)
        data.update({
            "check_interval": float(app.interval_var.get()),
            "red_pixel_threshold": int(app.red_threshold_var.get()),
            "alert_popup_window_enabled": bool(app.alert_popup_window_var.get()),
            "reverse_alert_duration": int(app.reverse_alert_duration_var.get()),
            "reverse_alert_stable_time": int(app.reverse_alert_stable_time_var.get()),
            "monitor_index": int(getattr(app, "monitor_index", 0)),
            "monitor_id": getattr(app, "monitor_id", None),
            "minimize_to_tray_enabled": bool(app.minimize_to_tray_enabled.get()),
            "show_log_enabled": bool(app.show_log_enabled.get()),
            "show_region_overlay": bool(app.show_region_overlay_var.get()),
            "show_reverse_overlay": bool(app.show_reverse_overlay_var.get()),
            "auto_reverse_on_alert": bool(app.auto_reverse_on_alert_var.get()),
        })
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        app.log_message(f"保存参数设置到缓存文件时出错: {str(e)}")


def update_parameter_from_entry(app, param_type):
    try:
        if param_type == "interval":
            value = float(app.interval_entry.get())
            if 0.1 <= value <= 2.0:
                app.interval_var.set(value)
                app.check_interval = value
                app.interval_label.configure(text=f"{value:.1f}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "检测间隔必须在0.1到2.0之间")
        elif param_type == "red":
            value = int(app.red_threshold_entry.get())
            if 1 <= value <= 1000:
                app.red_threshold_var.set(value)
                app.red_pixel_threshold = value
                app.red_threshold_label.configure(text=f"{value}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "红色阈值必须在1到1000之间")
        elif param_type == "reverse_duration":
            value = int(app.reverse_alert_duration_entry.get())
            if 1 <= value <= 60:
                app.reverse_alert_duration_var.set(value)
                app.reverse_alert_duration = value
                app.reverse_alert_duration_label.configure(text=f"{value}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "蓝白保持时间必须在1到60秒之间")
        elif param_type == "reverse_stable":
            value = int(app.reverse_alert_stable_time_entry.get())
            if 1 <= value <= 10:
                app.reverse_alert_stable_time_var.set(value)
                app.reverse_alert_stable_time = value
                app.reverse_alert_stable_time_label.configure(text=f"{value}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "蓝白稳定时间必须在1到10秒之间")
    except ValueError:
        messagebox.showerror("错误", "请输入有效的数值")


def update_interval_label(app, value):
    value = float(value)
    app.interval_label.configure(text=f"{value:.1f}")
    app.interval_entry.delete(0, tk.END)
    app.interval_entry.insert(0, f"{value:.1f}")


def update_red_threshold_label(app, value):
    value = int(float(value))
    app.red_threshold_label.configure(text=f"{value}")
    app.red_threshold_entry.delete(0, tk.END)
    app.red_threshold_entry.insert(0, f"{value}")


def update_reverse_alert_duration_label(app, value):
    value = int(float(value))
    app.reverse_alert_duration_label.configure(text=f"{value}")
    app.reverse_alert_duration_entry.delete(0, tk.END)
    app.reverse_alert_duration_entry.insert(0, f"{value}")


def update_reverse_alert_stable_time_label(app, value):
    value = int(float(value))
    app.reverse_alert_stable_time_label.configure(text=f"{value}")
    app.reverse_alert_stable_time_entry.delete(0, tk.END)
    app.reverse_alert_stable_time_entry.insert(0, f"{value}")
