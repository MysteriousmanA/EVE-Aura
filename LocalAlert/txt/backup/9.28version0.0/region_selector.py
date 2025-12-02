# region_selector.py
import tkinter as tk
from tkinter import ttk

def open_region_selector_from_main(app):
    app.set_region_btn.configure(state="disabled")
    def reenable_button():
        if not app.is_monitoring:
            app.set_region_btn.configure(state="normal")
    region_selector = RegionSelector(app)
    app.root.wait_window(region_selector.window)
    if app.capture_region:
        x, y, w, h = app.capture_region
        app.log_message(f"捕捉区域已设置: ({x}, {y}, {w}x{h})")
        if hasattr(app, 'region_text'):
            app.region_text.delete(0, tk.END)
            app.region_text.insert(0, f"(x1={x}, y1={y}, x2={x+w}, y2={y+h}，{w}x{h})")
        from config_manager import save_region_to_cache # Import inside function to avoid circular import
        save_region_to_cache(app, x, y, w, h)
    reenable_button()

def set_capture_region(app):
    if hasattr(app, 'manual_set_region_btn'):
        app.manual_set_region_btn.configure(state="disabled")
    if hasattr(app, 'text_set_btn'):
         app.text_set_btn.configure(state="disabled")
    def reenable_buttons():
        if not app.is_monitoring:
            if hasattr(app, 'manual_set_region_btn'):
                app.manual_set_region_btn.configure(state="normal")
            if hasattr(app, 'text_set_btn'):
                 app.text_set_btn.configure(state="normal")
    region_selector = RegionSelector(app)
    app.root.wait_window(region_selector.window)
    if app.capture_region:
        x, y, w, h = app.capture_region
        app.log_message(f"捕捉区域已设置: ({x}, {y}, {w}x{h})")
        if hasattr(app, 'region_text'):
            app.region_text.delete(0, tk.END)
            app.region_text.insert(0, f"(x1={x}, y1={y}, x2={x+w}, y2={y+h}，{w}x{h})")
        from config_manager import save_region_to_cache
        save_region_to_cache(app, x, y, w, h)
    reenable_buttons()

class RegionSelector:
    def __init__(self, parent_system):
        self.parent = parent_system
        self.window = tk.Toplevel(parent_system.root)
        self.window.title("选择捕捉区域")
        self.window.geometry("400x200")
        info_label = ttk.Label(
            self.window,
            text="请在接下来的1秒内选择屏幕区域\n点击并拖拽鼠标选择区域",
            font=("Arial", 12),
            foreground="blue"
        )
        info_label.pack(pady=20)
        self.countdown_label = ttk.Label(self.window, text="1", font=("Arial", 20, "bold"))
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
        self.window.destroy()
        selector = RegionSelectionWindow(self.parent)
        selector.run()

class RegionSelectionWindow:
    def __init__(self, parent_system):
        self.parent = parent_system
        self.root = tk.Tk()
        self.root.attributes('-fullscreen', True)
        self.root.attributes('-alpha', 0.3)
        self.root.configure(bg='gray')
        self.root.title("区域选择")
        self.root.bind('<Button-1>', self.on_click)
        self.root.bind('<B1-Motion>', self.on_drag)
        self.root.bind('<ButtonRelease-1>', self.on_release)
        self.root.bind('<Escape>', lambda e: self.root.destroy())
        self.start_x = None
        self.start_y = None
        self.rect = None
        self.canvas = tk.Canvas(self.root, cursor='cross')
        self.canvas.pack(fill=tk.BOTH, expand=True)

    def on_click(self, event):
        self.start_x = event.x
        self.start_y = event.y

    def on_drag(self, event):
        if self.start_x is not None and self.start_y is not None:
            self.canvas.delete("selection")
            self.canvas.create_rectangle(
                self.start_x, self.start_y, event.x, event.y,
                outline='red', width=2, tags="selection"
            )

    def on_release(self, event):
        if self.start_x is not None and self.start_y is not None:
            x1, y1 = min(self.start_x, event.x), min(self.start_y, event.y)
            x2, y2 = max(self.start_x, event.x), max(self.start_y, event.y)
            width = x2 - x1
            height = y2 - y1
            if width > 10 and height > 10:
                self.parent.capture_region = (x1, y1, width, height)
                self.parent.log_message(f"区域选择完成: (x1={x1}, y1={y1}, x2={x2}, y2={y2}，{width}x{height})")
                if hasattr(self.parent, 'region_text'):
                    self.parent.region_text.delete(0, tk.END)
                    self.parent.region_text.insert(0, f"(x1={x1}, y1={y1}, x2={x2}, y2={y2}，{width}x{height})")
                from config_manager import save_region_to_cache
                save_region_to_cache(self.parent, x1, y1, width, height)
            else:
                self.parent.log_message("选择区域太小，已忽略")
        self.root.destroy()

    def run(self):
        self.root.mainloop()
