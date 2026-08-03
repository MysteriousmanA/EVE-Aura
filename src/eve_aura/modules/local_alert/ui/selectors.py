import tkinter as tk
from tkinter import ttk
from eve_aura.utils.fonts import scaled_font
from eve_aura.utils.safe import safe_call


def _safe_set_entry(entry, text: str):
    if entry is None:
        return
    if not safe_call(entry.winfo_exists):
        return
    safe_call(entry.delete, 0, tk.END)
    safe_call(entry.insert, 0, text)


def _format_region_text(region):
    if not region:
        return ""
    x, y, w, h = region
    return f"(x1={x}, y1={y}, x2={x + w}, y2={y + h}, {w}x{h})"


def open_region_selector_for(app, reverse=False):
    """Open the fullscreen region selector for forward (reverse=False) or reverse region."""
    btn = app.reverse_set_region_btn if reverse else app.set_region_btn
    if btn:
        btn.configure(state="disabled")

    region_selector = _RegionSelector(app, reverse=reverse)
    app.root.wait_window(region_selector.window)

    region = app.reverse_capture_region if reverse else app.capture_region
    target_name = "反预警" if reverse else "正向预警"

    if region:
        x, y, w, h = region
        app.log_message(f"{target_name}捕捉区域已设置: ({x}, {y}, {w}x{h})")
        entry = app.reverse_region_text if reverse else app.region_text
        if entry:
            _safe_set_entry(entry, _format_region_text(region))
        from ..config import manager as config_manager
        config_manager.save_region_to_cache(app, x, y, w, h, reverse=reverse)

    def reenable():
        if not app.is_monitoring and not app.reverse_is_monitoring:
            if btn:
                btn.configure(state="normal")
    app.root.after(100, reenable)


class _RegionSelector:
    """倒计时后打开全屏区域选择器。"""

    def __init__(self, parent_system, reverse=False):
        self.parent = parent_system
        self.reverse = reverse
        self.window = tk.Toplevel(parent_system.root)
        self.window.title("选择捕捉区域")
        self.window.geometry("400x200")
        target_name = "反预警" if reverse else "正向预警"
        info_label = ttk.Label(
            self.window,
            text=f"请选择{target_name}监控区域\n点击并拖拽鼠标选择区域",
            font=scaled_font(0.8),
            foreground="blue",
        )
        info_label.pack(pady=20)
        self.countdown_label = ttk.Label(self.window, text="1", font=scaled_font(1.0, bold=True))
        self.countdown_label.pack()
        self.countdown = 1
        self.start_countdown()

    def start_countdown(self):
        if self.countdown > 0:
            self.countdown_label.configure(text=str(self.countdown))
            self.countdown -= 1
            self.window.after(1000, self.start_countdown)
        else:
            self.select_region()

    def select_region(self):
        self.window.withdraw()
        selector = RegionSelectionWindow(self.parent, reverse=self.reverse)
        self.parent.root.wait_window(selector.root)
        self.window.destroy()


class RegionSelectionWindow:
    """全屏区域选择窗口（使用 Toplevel 而非 Tk，避免阻塞主事件循环）。"""

    def __init__(self, parent_system, reverse=False):
        self.parent = parent_system
        self.reverse = reverse
        self.root = tk.Toplevel(self.parent.root)
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-alpha", 0.3)
        self.root.configure(bg="gray")
        self.root.title("区域选择")
        self.root.bind("<Button-1>", self.on_click)
        self.root.bind("<B1-Motion>", self.on_drag)
        self.root.bind("<ButtonRelease-1>", self.on_release)
        self.root.bind("<Escape>", lambda e: self.root.destroy())
        self.start_x = None
        self.start_y = None
        self.canvas = tk.Canvas(self.root, cursor="cross")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.root.grab_set()

    def on_click(self, event):
        self.start_x = event.x
        self.start_y = event.y

    def on_drag(self, event):
        if self.start_x is not None and self.start_y is not None:
            self.canvas.delete("selection")
            self.canvas.create_rectangle(
                self.start_x, self.start_y, event.x, event.y,
                outline="red", width=2, tags="selection",
            )

    def on_release(self, event):
        if self.start_x is not None and self.start_y is not None:
            x1, y1 = min(self.start_x, event.x), min(self.start_y, event.y)
            x2, y2 = max(self.start_x, event.x), max(self.start_y, event.y)
            width = x2 - x1
            height = y2 - y1
            if width > 10 and height > 10:
                target_name = "反预警" if self.reverse else "正向预警"
                if self.reverse:
                    self.parent.reverse_capture_region = (x1, y1, width, height)
                else:
                    self.parent.capture_region = (x1, y1, width, height)
                self.parent.log_message(
                    f"{target_name}区域选择完成: ({x1}, {y1}, {width}x{height})"
                )
                entry = self.parent.reverse_region_text if self.reverse else self.parent.region_text
                if entry:
                    _safe_set_entry(
                        entry,
                        f"(x1={x1}, y1={y1}, x2={x2}, y2={y2}, {width}x{height})",
                    )
                from ..config import manager as config_manager
                config_manager.save_region_to_cache(self.parent, x1, y1, width, height, reverse=self.reverse)
            else:
                self.parent.log_message("选择区域太小，已忽略")
        self.root.destroy()


def set_capture_region(app):
    """Open the forward capture-region selector from the main UI."""
    if hasattr(app, "manual_set_region_btn"):
        app.manual_set_region_btn.configure(state="disabled")
    if hasattr(app, "text_set_btn"):
        app.text_set_btn.configure(state="disabled")

    open_region_selector_for(app, reverse=False)

    def reenable():
        if not app.is_monitoring and not app.reverse_is_monitoring:
            if hasattr(app, "manual_set_region_btn"):
                app.manual_set_region_btn.configure(state="normal")
            if hasattr(app, "text_set_btn"):
                app.text_set_btn.configure(state="normal")
    app.root.after(100, reenable)
