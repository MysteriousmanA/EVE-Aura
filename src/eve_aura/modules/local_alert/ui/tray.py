import os
import threading

import pystray
from PIL import Image, ImageDraw
from pystray import MenuItem as item

from eve_aura.services.concurrency import TaskRunner
from eve_aura.utils.safe import safe_call


def create_tray_icon(app):
    def _find_icon(name):
        resolver = getattr(app, "_resolve_asset_path", None)
        if callable(resolver):
            resolved = resolver(name)
            if resolved and os.path.exists(resolved):
                return resolved

        candidates = []
        current_dir = getattr(app, "current_directory", None)
        if current_dir:
            candidates.append(os.path.join(current_dir, "assets"))
            candidates.append(current_dir)
        cache_dir = getattr(app, "cache_directory", None)
        if cache_dir:
            candidates.append(cache_dir)
        module_dir = os.path.dirname(os.path.abspath(__file__))
        candidates.append(module_dir)

        seen = set()
        for base_dir in candidates:
            normalized = os.path.normpath(base_dir)
            if normalized in seen:
                continue
            seen.add(normalized)
            path = os.path.join(normalized, name)
            if os.path.exists(path):
                return path

        return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)

    icon_path = _find_icon("tray_icon.png")
    icon_image = None
    if os.path.exists(icon_path):
        try:
            icon_image = Image.open(icon_path)
            if icon_image.mode != "RGBA":
                icon_image = icon_image.convert("RGBA")
            app.log_message(f"加载托盘图标: {icon_path}")
        except Exception as e:
            app.log_message(f"加载托盘图标失败: {e}")
    else:
        app.log_message(f"图标文件不存在: {icon_path}，使用默认图标")
        icon_image = Image.new("RGBA", (64, 64), (255, 255, 255, 0))
        draw = ImageDraw.Draw(icon_image)
        draw.ellipse((10, 10, 54, 54), fill="red", outline="white", width=3)
        draw.text((32, 32), "EVE", fill="white", anchor="mm")

    def on_show():
        show_window(app)

    def on_start():
        start_monitoring_from_tray(app)

    def on_stop():
        stop_monitoring_from_tray(app)

    def on_quit():
        quit_application(app)

    if app.is_monitoring:
        menu = (
            item("显示窗口", on_show, default=True),
            item("停止预警", on_stop),
            item("退出", on_quit),
        )
    else:
        menu = (
            item("显示窗口", on_show, default=True),
            item("开始预警", on_start),
            item("退出", on_quit),
        )
    return pystray.Icon("EVE Alert", icon_image, "EVE Aura", menu)


def minimize_to_tray(app):
    app.is_hidden = True
    app.root.withdraw()
    _stop_tray(app)
    app.tray_icon = create_tray_icon(app)
    app.tray_thread = TaskRunner(
        target=lambda _runner: app.tray_icon.run(),
        name="tray-icon",
    )
    app.tray_thread.start()


def show_window(app):
    app.is_hidden = False
    app.root.deiconify()
    _stop_tray(app)


def _stop_tray(app) -> None:
    """Stop pystray icon and join its thread if present."""
    icon = getattr(app, "tray_icon", None)
    if icon is not None:
        safe_call(icon.stop)
    thread = getattr(app, "tray_thread", None)
    if thread is not None:
        if hasattr(thread, "stop"):
            safe_call(thread.stop, timeout=2.0)
        else:
            safe_call(thread.join, timeout=2.0)
    app.tray_icon = None
    app.tray_thread = None


def start_monitoring_from_tray(app):
    if not app.is_monitoring:
        app.root.after(0, app.toggle_monitoring)


def stop_monitoring_from_tray(app):
    if app.is_monitoring:
        app.root.after(0, app.toggle_monitoring)


def quit_application(app):
    app.user_initiated_exit = True
    if hasattr(app, "request_shutdown"):
        safe_call(app.request_shutdown)
    else:
        app.is_monitoring = False
        _stop_tray(app)
    safe_call(app.root.after, 0, app.root.destroy)
