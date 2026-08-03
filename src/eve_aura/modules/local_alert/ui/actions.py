import os
from tkinter import messagebox
from ..config import manager as config_manager


def clear_all_cache(app):
    try:
        cache_files = ["ZoneCache.json", "ParameterCache.json"]
        for cache_file in cache_files:
            file_path = os.path.join(app.cache_directory, cache_file)
            if os.path.exists(file_path):
                os.remove(file_path)
        app.log_message("缓存已清除")
        messagebox.showinfo("成功", "所有缓存文件已清除")
    except Exception as e:
        app.log_message(f"清除缓存失败: {e}")
        messagebox.showerror("错误", f"清除缓存失败: {e}")


def reset_to_defaults(app):
    try:
        result = messagebox.askyesno("确认", "确定要恢复所有设置为默认值吗？")
        if not result:
            return

        app.check_interval = 0.5
        app.red_pixel_threshold = 3
        app.alert_popup_window_enabled = True
        app.reverse_alert_duration = 5
        app.reverse_alert_stable_time = 3

        app.interval_var.set(app.check_interval)
        app.red_threshold_var.set(app.red_pixel_threshold)
        app.alert_popup_window_var.set(app.alert_popup_window_enabled)
        app.reverse_alert_duration_var.set(app.reverse_alert_duration)
        app.reverse_alert_stable_time_var.set(app.reverse_alert_stable_time)

        config_manager.save_parameters_to_cache(app)
        app.log_message("已恢复默认设置")
        messagebox.showinfo("成功", "所有设置已恢复为默认值")
    except Exception as e:
        app.log_message(f"恢复默认设置失败: {e}")
        messagebox.showerror("错误", f"恢复默认设置失败: {e}")


def set_region_from_text(app):
    config_manager.set_region_from_text(app)

def set_reverse_region_from_text(app):
    config_manager.set_region_from_text(app, reverse=True)


def save_parameters_to_cache(app):
    config_manager.save_parameters_to_cache(app)
