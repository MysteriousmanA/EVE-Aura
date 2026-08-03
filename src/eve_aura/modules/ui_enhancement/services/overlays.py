# -*- coding: utf-8 -*-
import tkinter as tk
from eve_aura.utils.safe import safe_call


def _try_set_transparent(window):
    try:
        window.attributes('-transparentcolor', 'black')
        return True
    except Exception:
        return False


def show_line_on_screen(view, line_data, index):
    """在屏幕上显示单条线"""
    if getattr(view, "_closed", False):
        return
    try:
        overlay = tk.Toplevel(view.window_root)
        overlay.overrideredirect(True)
        overlay.attributes('-topmost', True)

        if not _try_set_transparent(overlay):
            overlay.attributes('-alpha', 0.99)

        x1, y1 = line_data['start']
        x2, y2 = line_data['end']
        width = line_data.get('width', 2)

        if index == view.selected_line_index:
            color = view.selected_color
        else:
            color = line_data.get('color', '#0088ff')

        line_type = line_data['type']

        margin = 5
        if line_type == 'horizontal':
            min_x = min(x1, x2) - margin
            min_y = y1 - width // 2 - margin
            max_x = max(x1, x2) + margin
            max_y = y1 + width // 2 + margin
        else:
            min_x = x1 - width // 2 - margin
            min_y = min(y1, y2) - margin
            max_x = x1 + width // 2 + margin
            max_y = max(y1, y2) + margin

        win_width = max(max_x - min_x, 10)
        win_height = max(max_y - min_y, 10)

        overlay.geometry(f"{win_width}x{win_height}+{min_x}+{min_y}")
        overlay.configure(bg='black')

        canvas = tk.Canvas(
            overlay,
            bg='black',
            highlightthickness=0,
            width=win_width,
            height=win_height,
        )
        canvas.pack()

        canvas.create_line(
            x1 - min_x,
            y1 - min_y,
            x2 - min_x,
            y2 - min_y,
            fill=color,
            width=width,
            capstyle=tk.ROUND,
        )

        view.overlay_windows.append(overlay)

    except Exception as e:
        print(f"显示线条失败: {e}")


def refresh_all_overlays(view):
    """安全刷新所有覆盖层"""
    if view.refresh_lock or getattr(view, "_closed", False):
        return
    view.refresh_lock = True

    try:
        def destroy_overlays():
            for overlay in view.overlay_windows[:]:
                safe_call(overlay.destroy)
            view.overlay_windows.clear()
            if not getattr(view, "_closed", False):
                view.window_root.after(50, create_new_overlays)

        def create_new_overlays():
            if getattr(view, "_closed", False):
                view.refresh_lock = False
                return
            for i, line_data in enumerate(view.lines):
                try:
                    show_line_on_screen(view, line_data, i)
                except Exception as e:
                    print(f"创建覆盖层失败 {i}: {e}")
            view.refresh_lock = False

        view.window_root.after(0, destroy_overlays)
    except Exception as e:
        print(f"刷新覆盖层失败: {e}")
        view.refresh_lock = False


def toggle_visibility(view):
    """切换所有线条可见性"""
    if view.is_showing:
        for overlay in view.overlay_windows:
            safe_call(overlay.withdraw)
        view.is_showing = False
        view.status_label.config(text="线条已隐藏", foreground="orange")
    else:
        for overlay in view.overlay_windows:
            safe_call(overlay.deiconify)
        view.is_showing = True
        view.status_label.config(text="线条已显示", foreground="green")
