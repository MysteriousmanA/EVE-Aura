# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, messagebox
from eve_aura.utils.fonts import scaled_font
from eve_aura.utils.safe import safe_call


def _try_set_transparent(window):
    try:
        window.attributes('-transparentcolor', 'black')
        return True
    except Exception:
        return False


class RegionSelectionWindow:
    """全屏区域选择窗口"""
    def __init__(self, parent):
        self.parent = parent
        self.window = tk.Toplevel(parent)
        self.window.attributes('-fullscreen', True)
        self.window.attributes('-alpha', 0.25)
        self.window.configure(bg='gray')
        self.window.title("区域选择")
        self.window.transient(parent)
        self.window.grab_set()
        self.window.focus_set()

        self.start_x = None
        self.start_y = None
        self.selected_region = None
        self.rect_id = None

        self.canvas = tk.Canvas(self.window, cursor='cross', highlightthickness=0, bg='gray')
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.bind('<Button-1>', self.on_click)
        self.canvas.bind('<B1-Motion>', self.on_drag)
        self.canvas.bind('<ButtonRelease-1>', self.on_release)
        self.window.bind('<Escape>', lambda e: self.cancel_selection())

        self.hint = self.canvas.create_text(
            self.window.winfo_screenwidth() // 2,
            self.window.winfo_screenheight() // 2,
            text="点击并拖动选择监控区域\nESC 取消",
            fill='white',
            font=scaled_font(1.1, bold=True),
            justify=tk.CENTER
        )

    def on_click(self, event):
        self.start_x = event.x
        self.start_y = event.y
        self.canvas.delete(self.hint)
        if self.rect_id:
            self.canvas.delete(self.rect_id)

    def on_drag(self, event):
        if self.start_x is not None and self.start_y is not None:
            if self.rect_id:
                self.canvas.delete(self.rect_id)
            x1, y1 = self.start_x, self.start_y
            x2, y2 = event.x, event.y
            self.rect_id = self.canvas.create_rectangle(
                x1, y1, x2, y2,
                outline='#00ff00', width=3, dash=(5, 2)
            )

    def on_release(self, event):
        if self.start_x is not None and self.start_y is not None:
            x1 = min(self.start_x, event.x)
            y1 = min(self.start_y, event.y)
            x2 = max(self.start_x, event.x)
            y2 = max(self.start_y, event.y)
            width = x2 - x1
            height = y2 - y1

            if width > 30 and height > 30:
                self.selected_region = (x1, y1, width, height)
            else:
                messagebox.showwarning("提示", "选择的区域过小，请重新选择（最小 30x30 像素）")
                self.selected_region = None
        self.window.destroy()

    def cancel_selection(self):
        self.selected_region = None
        self.window.destroy()

    def run(self):
        self.window.wait_window()
        return self.selected_region


class RegionOverlay:
    """在选定区域显示蓝色边框"""
    def __init__(self, app, region_index):
        self.app = app
        self.region_index = region_index
        self.overlay = None

    def show(self, region):
        """显示指定区域的覆盖层"""
        self.hide()
        if not region:
            return
        try:
            x, y, w, h = region
            self.overlay = tk.Toplevel(self.app.root)
            self.overlay.overrideredirect(True)
            self.overlay.attributes('-topmost', True)
            if not _try_set_transparent(self.overlay):
                self.overlay.attributes('-alpha', 0.99)
            self.overlay.geometry(f"{w}x{h}+{x}+{y}")
            self.overlay.configure(bg='black')

            canvas = tk.Canvas(self.overlay, bg='black', highlightthickness=0)
            canvas.pack(fill=tk.BOTH, expand=True)
            blue_color = '#0088ff'
            canvas.create_rectangle(2, 2, w - 3, h - 3, outline=blue_color, width=3)
        except Exception as e:
            print(f"区域{self.region_index + 1}覆盖层显示失败: {e}")

    def hide(self):
        if self.overlay:
            safe_call(self.overlay.destroy)
            self.overlay = None
