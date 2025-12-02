# ui_and_utils.py
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import cv2
import threading
import pystray
from pystray import MenuItem as item
import time
import os
from datetime import datetime
import sys

# ----------------------------
# 区域覆盖层窗口
# ----------------------------
class RegionOverlayWindow:
    def __init__(self, app):
        self.app = app
        self.overlay_window = None

    def show(self):
        """显示区域边框"""
        if self.overlay_window is not None:
            self.hide()

        if not self.app.capture_region:
            return

        x, y, w, h = self.app.capture_region
        self.overlay_window = tk.Toplevel(self.app.root)
        # 设置窗口属性：无边框、置顶、透明
        self.overlay_window.overrideredirect(True)
        self.overlay_window.attributes('-topmost', True)
        self.overlay_window.attributes('-transparentcolor', 'black')
        self.overlay_window.geometry(f"{w}x{h}+{x}+{y}")

        # 创建一个Canvas来绘制边框
        canvas = tk.Canvas(self.overlay_window, bg='black', highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)
        canvas.create_rectangle(0, 0, w-1, h-1, outline='green', width=2)

    def hide(self):
        """隐藏区域边框"""
        if self.overlay_window is not None:
            try:
                self.overlay_window.destroy()
            except:
                pass
            finally:
                self.overlay_window = None

# === 新增：全屏覆盖区域覆盖层窗口 ===
class FullscreenCoverOverlayWindow:
    def __init__(self, app):
        self.app = app
        self.overlay_window = None

    def show(self):
        """显示全屏覆盖区域边框"""
        if self.overlay_window is not None:
            self.hide()

        if not self.app.fullscreen_cover_region:
            return

        x, y, w, h = self.app.fullscreen_cover_region
        self.overlay_window = tk.Toplevel(self.app.root)
        # 设置窗口属性：无边框、置顶、透明
        self.overlay_window.overrideredirect(True)
        self.overlay_window.attributes('-topmost', True)
        self.overlay_window.attributes('-transparentcolor', 'black')
        self.overlay_window.geometry(f"{w}x{h}+{x}+{y}")

        # 创建一个Canvas来绘制红色边框
        canvas = tk.Canvas(self.overlay_window, bg='black', highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)
        canvas.create_rectangle(0, 0, w-1, h-1, outline='red', width=2)

    def hide(self):
        """隐藏全屏覆盖区域边框"""
        if self.overlay_window is not None:
            try:
                self.overlay_window.destroy()
            except:
                pass
            finally:
                self.overlay_window = None

# ----------------------------
# Helper Functions
# ----------------------------
def log_message(app, message):
    if app.show_log_enabled.get():
        timestamp = datetime.now().strftime("%H:%M:%S")
        app.status_text.insert(tk.END, f"[{timestamp}] {message}\n")
        app.status_text.see(tk.END)

def update_display(app, image):
    if image is not None:
        try:
            h, w = image.shape[:2]
            canvas_width = app.display_canvas.winfo_width()
            canvas_height = app.display_canvas.winfo_height()
            if canvas_width <= 1:
                canvas_width = 400
            if canvas_height <= 1:
                canvas_height = 150
            scale_w = canvas_width / w
            scale_h = canvas_height / h
            scale = min(scale_w, scale_h, 1.0)
            new_w = int(w * scale)
            new_h = int(h * scale)
            resized_image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
            if len(resized_image.shape) == 3:
                rgb_image = cv2.cvtColor(resized_image, cv2.COLOR_BGR2RGB)
            else:
                rgb_image = cv2.cvtColor(resized_image, cv2.COLOR_GRAY2RGB)
            pil_image = Image.fromarray(rgb_image)
            app.screenshot_image = ImageTk.PhotoImage(pil_image)
            app.display_canvas.delete("all")
            x = (canvas_width - new_w) // 2
            y = (canvas_height - new_h) // 2
            app.display_canvas.create_image(x, y, anchor=tk.NW, image=app.screenshot_image)
            app.display_canvas.update_idletasks()
        except Exception:
            pass

def update_background_display(app, index):
    if app.background_templates[index] is not None:
        try:
            h, w = app.background_templates[index].shape[:2]
            canvas_width = app.background_canvases[index].winfo_width()
            canvas_height = app.background_canvases[index].winfo_height()
            if canvas_width <= 1:
                canvas_width = 150
            if canvas_height <= 1:
                canvas_height = 100
            scale_w = canvas_width / w
            scale_h = canvas_height / h
            scale = min(scale_w, scale_h, 1.0)
            new_w = int(w * scale)
            new_h = int(h * scale)
            resized_image = cv2.resize(app.background_templates[index], (new_w, new_h), interpolation=cv2.INTER_AREA)
            if len(resized_image.shape) == 3:
                rgb_image = cv2.cvtColor(resized_image, cv2.COLOR_BGR2RGB)
            else:
                rgb_image = cv2.cvtColor(resized_image, cv2.COLOR_GRAY2RGB)
            pil_image = Image.fromarray(rgb_image)
            app.background_template_tks[index] = ImageTk.PhotoImage(pil_image)
            app.background_canvases[index].delete("all")
            x = (canvas_width - new_w) // 2
            y = (canvas_height - new_h) // 2
            app.background_canvases[index].create_image(x, y, anchor=tk.NW, image=app.background_template_tks[index])
            app.background_canvases[index].update_idletasks()
        except Exception as e:
            app.log_message(f"更新背景 {index+1} 显示时出错: {e}")
    else:
        app.background_canvases[index].delete("all")
        app.background_canvases[index].create_text(
            app.background_canvases[index].winfo_width() // 2,
            app.background_canvases[index].winfo_height() // 2,
            text=f"无背景 {index+1}",
            fill="white"
        )

def toggle_topmost(app):
    app.is_topmost = not app.is_topmost
    app.root.attributes('-topmost', app.is_topmost)
    if app.is_topmost:
        app.topmost_btn.configure(text="📍", bg='#ADD8E6')
        log_message(app, "窗口已置顶")
    else:
        app.topmost_btn.configure(text="📌", bg='lightgray')
        log_message(app, "窗口已取消置顶")

# ----------------------------
# Region Selector
# ----------------------------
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
        from config_manager import save_region_to_cache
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

# === 新增：全屏覆盖区域选择函数 ===
def open_fullscreen_region_selector_from_main(app):
    if hasattr(app, 'set_fullscreen_region_btn'):
        app.set_fullscreen_region_btn.configure(state="disabled")
    if hasattr(app, 'manual_set_fullscreen_region_btn'):
        app.manual_set_fullscreen_region_btn.configure(state="disabled")
    def reenable_buttons():
        if not app.is_monitoring:
            if hasattr(app, 'set_fullscreen_region_btn'):
                app.set_fullscreen_region_btn.configure(state="normal")
            if hasattr(app, 'manual_set_fullscreen_region_btn'):
                app.manual_set_fullscreen_region_btn.configure(state="normal")
    region_selector = FullscreenRegionSelector(app)
    app.root.wait_window(region_selector.window)
    if app.fullscreen_cover_region:
        x, y, w, h = app.fullscreen_cover_region
        app.log_message(f"全屏覆盖区域已设置: ({x}, {y}, {w}x{h})")
        if hasattr(app, 'fullscreen_region_text'):
            app.fullscreen_region_text.delete(0, tk.END)
            app.fullscreen_region_text.insert(0, f"(x1={x}, y1={y}, x2={x+w}, y2={y+h}，{w}x{h})")
        from config_manager import save_fullscreen_region_to_cache
        save_fullscreen_region_to_cache(app, x, y, w, h)
    reenable_buttons()

def set_fullscreen_cover_region(app):
    if hasattr(app, 'manual_set_fullscreen_region_btn'):
        app.manual_set_fullscreen_region_btn.configure(state="disabled")
    if hasattr(app, 'set_fullscreen_region_btn'):
        app.set_fullscreen_region_btn.configure(state="disabled")
    def reenable_buttons():
        if not app.is_monitoring:
            if hasattr(app, 'manual_set_fullscreen_region_btn'):
                app.manual_set_fullscreen_region_btn.configure(state="normal")
            if hasattr(app, 'set_fullscreen_region_btn'):
                app.set_fullscreen_region_btn.configure(state="normal")
    region_selector = FullscreenRegionSelector(app)
    app.root.wait_window(region_selector.window)
    if app.fullscreen_cover_region:
        x, y, w, h = app.fullscreen_cover_region
        app.log_message(f"全屏覆盖区域已设置: ({x}, {y}, {w}x{h})")
        if hasattr(app, 'fullscreen_region_text'):
            app.fullscreen_region_text.delete(0, tk.END)
            app.fullscreen_region_text.insert(0, f"(x1={x}, y1={y}, x2={x+w}, y2={y+h}，{w}x{h})")
        from config_manager import save_fullscreen_region_to_cache
        save_fullscreen_region_to_cache(app, x, y, w, h)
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

# === 新增：全屏覆盖区域选择器 ===
class FullscreenRegionSelector:
    def __init__(self, parent_system):
        self.parent = parent_system
        self.window = tk.Toplevel(parent_system.root)
        self.window.title("选择全屏覆盖检测区域")
        self.window.geometry("400x200")
        info_label = ttk.Label(
            self.window,
            text="请在接下来的1秒内选择全屏覆盖检测区域\n点击并拖拽鼠标选择区域",
            font=("Arial", 12),
            foreground="red"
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
        selector = FullscreenRegionSelectionWindow(self.parent)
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

# === 新增：全屏覆盖区域选择窗口 ===
class FullscreenRegionSelectionWindow:
    def __init__(self, parent_system):
        self.parent = parent_system
        self.root = tk.Tk()
        self.root.attributes('-fullscreen', True)
        self.root.attributes('-alpha', 0.3)
        self.root.configure(bg='gray')
        self.root.title("全屏覆盖区域选择")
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
                self.parent.fullscreen_cover_region = (x1, y1, width, height)
                self.parent.log_message(f"全屏覆盖区域选择完成: (x1={x1}, y1={y1}, x2={x2}, y2={y2}，{width}x{height})")
                if hasattr(self.parent, 'fullscreen_region_text'):
                    self.parent.fullscreen_region_text.delete(0, tk.END)
                    self.parent.fullscreen_region_text.insert(0, f"(x1={x1}, y1={y1}, x2={x2}, y2={y2}，{width}x{height})")
                from config_manager import save_fullscreen_region_to_cache
                save_fullscreen_region_to_cache(self.parent, x1, y1, width, height)
            else:
                self.parent.log_message("选择区域太小，已忽略")
        self.root.destroy()

    def run(self):
        self.root.mainloop()

# ----------------------------
# Tray Icon Handler
# ----------------------------
def create_tray_icon(app):
    icon_path = os.path.join(app.current_directory, "icon.png")
    icon_image = None
    if os.path.exists(icon_path):
        try:
            icon_image = Image.open(icon_path)
            if icon_image.mode != 'RGBA':
                icon_image = icon_image.convert('RGBA')
        except:
            pass
    def on_show(): show_window(app)
    def on_start(): start_monitoring_from_tray(app)
    def on_stop(): stop_monitoring_from_tray(app)
    def on_quit(): quit_application(app)

    if app.is_monitoring:
        menu = (
            item('显示窗口', on_show, default=True),
            item('停止预警', on_stop),
            item('退出', on_quit)
        )
    else:
        menu = (
            item('显示窗口', on_show, default=True),
            item('开始预警', on_start),
            item('退出', on_quit)
        )
    return pystray.Icon("EVE Alert", icon_image, "EVE本地预警", menu)

def minimize_to_tray(app):
    app.is_hidden = True
    app.root.withdraw()
    if app.tray_icon:
        try:
            app.tray_icon.stop()
        except:
            pass
    app.tray_icon = create_tray_icon(app)
    threading.Thread(target=app.tray_icon.run, daemon=True).start()

def show_window(app):
    app.is_hidden = False
    app.root.deiconify()
    if app.tray_icon:
        app.tray_icon.stop()
        app.tray_icon = None

def start_monitoring_from_tray(app):
    if not app.is_monitoring:
        app.root.after(0, app.toggle_monitoring)

def stop_monitoring_from_tray(app):
    if app.is_monitoring:
        app.root.after(0, app.toggle_monitoring)

def quit_application(app):
    app.user_initiated_exit = True
    app.is_monitoring = False
    if app.tray_icon:
        try:
            app.tray_icon.stop()
        except:
            pass
        app.tray_icon = None
    try:
        app.root.destroy()
    except:
        pass
    os._exit(0)

# Helpers
def set_region_from_text(app):
    from config_manager import set_region_from_text as _set
    _set(app)

# === 新增：从文本设置全屏覆盖区域 ===
def set_fullscreen_region_from_text(app):
    from config_manager import set_fullscreen_region_from_text as _set
    _set(app)

def save_parameters_to_cache(app):
    from config_manager import save_parameters_to_cache as _save
    _save(app)

# ----------------------------
# UI Setup - 新的分页结构
# ----------------------------

def setup_ui(app):
    custom_title_bar = tk.Frame(app.root, bg='lightgray', height=30, relief='raised', bd=1)
    custom_title_bar.pack(side=tk.TOP, fill=tk.X)
    custom_title_bar.pack_propagate(False)
    
    # === 修改：将 topmost_btn 保存到 app 实例中 ===
    app.topmost_btn = tk.Button(
        custom_title_bar,
        text="📌",
        command=lambda: toggle_topmost(app),
        width=3,
        height=1,
        font=("Arial", 10),
        bg='lightgray',
        relief='flat',
        bd=1,
        highlightthickness=0
    )
    app.topmost_btn.pack(side=tk.LEFT, padx=2, pady=2)
    
    title_label = tk.Label(custom_title_bar, text="窗口置顶，点击左侧按钮", bg='lightgray', font=("Arial", 10))
    title_label.pack(side=tk.LEFT, padx=10, pady=5)
    
    # 主分页
    notebook = ttk.Notebook(app.root)
    notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
    
    # 1. 预警功能 - 母分页
    alert_function_frame = ttk.Frame(notebook, padding="5")
    notebook.add(alert_function_frame, text='预警功能')
    
    # 在预警功能母分页内创建子分页
    alert_sub_notebook = ttk.Notebook(alert_function_frame)
    alert_sub_notebook.pack(fill=tk.BOTH, expand=True)
    
    # 1.1 预警主页 - 子分页
    alert_main_frame = ttk.Frame(alert_sub_notebook, padding="5")
    alert_sub_notebook.add(alert_main_frame, text='预警主页')
    
    # 1.2 自定义参数 - 子分页
    custom_params_frame = ttk.Frame(alert_sub_notebook, padding="5")
    alert_sub_notebook.add(custom_params_frame, text='自定义参数')
    
    # 2. 软件设置 - 母分页
    settings_frame = ttk.Frame(notebook, padding="5")
    notebook.add(settings_frame, text='软件设置')
    
    # 在软件设置母分页内创建子分页
    settings_sub_notebook = ttk.Notebook(settings_frame)
    settings_sub_notebook.pack(fill=tk.BOTH, expand=True)
    
    # 2.1 界面设置 - 子分页
    interface_settings_frame = ttk.Frame(settings_sub_notebook, padding="10")
    settings_sub_notebook.add(interface_settings_frame, text='界面设置')
    
    # 2.2 高级设置 - 子分页
    advanced_settings_frame = ttk.Frame(settings_sub_notebook, padding="10")
    settings_sub_notebook.add(advanced_settings_frame, text='高级设置')
    
    # ==================== 预警主页子分页内容 ====================
    title_label_main = ttk.Label(alert_main_frame, text="EVE本地预警", font=("Arial", 14, "bold"))
    title_label_main.pack(pady=(0, 5))
    
    control_frame = ttk.Frame(alert_main_frame)
    control_frame.pack(fill=tk.X, pady=(0, 5))
    
    app.toggle_btn = ttk.Button(
        control_frame,
        text="开始预警",
        command=lambda: app.toggle_monitoring(),
        style='Green.TButton'
    )
    app.toggle_btn.pack(side=tk.LEFT, padx=(0, 5))
    
    app.pause_btn = ttk.Button(
        control_frame,
        text="来白暂停预警",
        command=lambda: app.pause_alerting(),
        style='Green.TButton'
    )
    app.pause_btn.pack(side=tk.LEFT, padx=(0, 5))
    
    app.force_quit_btn = ttk.Button(
        control_frame,
        text="强制退出软件（无提示音）",
        command=lambda: app.force_quit(),
        style='Red.TButton'
    )
    app.force_quit_btn.pack(side=tk.RIGHT, padx=(5, 0))
    
    app.set_region_btn = ttk.Button(control_frame, text="手动划区", command=lambda: app._open_region_selector_from_main())
    app.set_region_btn.pack(side=tk.LEFT)
    
    main_display_frame = ttk.Frame(alert_main_frame)
    main_display_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 5))
    
    display_frame = ttk.LabelFrame(main_display_frame, text="实时显示", padding="5")
    display_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
    
    app.display_canvas = tk.Canvas(display_frame, bg='black', height=150)
    app.display_canvas.pack(fill=tk.BOTH, expand=True)
    
    background_main_frame = ttk.LabelFrame(main_display_frame, text="参照背景", padding="5")
    background_main_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))
    
    app.background_buttons = []
    app.background_canvases = []
    for i in range(3):
        bg_frame = ttk.Frame(background_main_frame)
        bg_frame.pack(pady=(0, 10) if i < 2 else (0, 0))
        set_btn = ttk.Button(bg_frame, text=f"设置为参照背景 {i+1}", command=lambda idx=i: app.set_background_template(idx))
        set_btn.pack(pady=(0, 5))
        bg_canvas = tk.Canvas(bg_frame, bg='gray', width=150, height=100)
        bg_canvas.pack(fill=tk.Y, expand=True)
        app.background_buttons.append(set_btn)
        app.background_canvases.append(bg_canvas)
    
    status_frame = ttk.LabelFrame(alert_main_frame, text="状态信息", padding="5")
    status_frame.pack(fill=tk.BOTH, expand=True)
    
    app.status_text = tk.Text(status_frame, height=6)
    scrollbar = ttk.Scrollbar(status_frame, orient=tk.VERTICAL, command=app.status_text.yview)
    app.status_text.configure(yscrollcommand=scrollbar.set)
    app.status_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    # ==================== 自定义参数子分页内容 ====================
    # 1. 红色像素检测设置
    red_detection_frame = ttk.LabelFrame(custom_params_frame, text="红色像素检测设置", padding="5")
    red_detection_frame.pack(fill=tk.X, pady=(0, 10))
    
    # 区域坐标设置
    text_input_frame = ttk.Frame(red_detection_frame)
    text_input_frame.pack(fill=tk.X, pady=(0, 10))
    
    ttk.Label(text_input_frame, text="区域坐标:").pack(side=tk.LEFT, padx=(0, 5))
    app.region_text = ttk.Entry(text_input_frame)
    app.region_text.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
    
    app.text_set_btn = ttk.Button(
        text_input_frame,
        text="设置",
        command=lambda: set_region_from_text(app),
        width=5
    )
    app.text_set_btn.pack(side=tk.LEFT)
    
    app.manual_set_region_btn = ttk.Button(text_input_frame, text="手动划区", command=lambda: app.set_capture_region())
    app.manual_set_region_btn.pack(side=tk.LEFT, padx=(5, 0))
    
    # 红色像素阈值设置
    red_threshold_frame = ttk.Frame(red_detection_frame)
    red_threshold_frame.pack(fill=tk.X, pady=(0, 5))
    ttk.Label(red_threshold_frame, text="红色像素阈值:", width=15, anchor='w').pack(side=tk.LEFT, padx=(0, 5))
    app.red_threshold_var = tk.IntVar(value=app.red_pixel_threshold)
    red_scale = ttk.Scale(red_threshold_frame, from_=1, to=1000, variable=app.red_threshold_var, orient=tk.HORIZONTAL)
    red_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
    
    red_value_frame = ttk.Frame(red_threshold_frame)
    red_value_frame.pack(side=tk.LEFT)
    app.red_threshold_label = ttk.Label(red_value_frame, text=f"{app.red_pixel_threshold}", width=4)
    app.red_threshold_label.pack(side=tk.LEFT)
    app.red_threshold_entry = ttk.Entry(red_value_frame, width=5)
    app.red_threshold_entry.pack(side=tk.LEFT, padx=(2, 0))
    app.red_threshold_entry.insert(0, f"{app.red_pixel_threshold}")
    
    red_confirm_btn = ttk.Button(
        red_value_frame,
        text="✓",
        width=2,
        command=lambda: app.update_parameter_from_entry('red')
    )
    red_confirm_btn.pack(side=tk.LEFT, padx=(2, 0))
    
    red_scale.configure(command=lambda v: [
        app.update_red_threshold_label(v),
        save_parameters_to_cache(app)
    ])
    
    # 2. 全屏覆盖检测设置
    fullscreen_detection_frame = ttk.LabelFrame(custom_params_frame, text="全屏覆盖检测设置", padding="5")
    fullscreen_detection_frame.pack(fill=tk.X, pady=(0, 10))
    
    # 全屏覆盖检测开关
    fullscreen_switch_frame = ttk.Frame(fullscreen_detection_frame)
    fullscreen_switch_frame.pack(fill=tk.X, pady=(0, 5))
    
    app.anti_fullscreen_checkbox = ttk.Checkbutton(
        fullscreen_switch_frame,
        text="启用防全屏覆盖检测",
        variable=app.anti_fullscreen_var,
        command=lambda: save_parameters_to_cache(app)
    )
    app.anti_fullscreen_checkbox.pack(side=tk.LEFT)
    ttk.Label(fullscreen_switch_frame, text="启用后，当全屏覆盖区域白色像素超过阈值时触发警报", foreground='gray').pack(side=tk.LEFT, padx=(10, 0))
    
    # 全屏覆盖检测区域设置
    fullscreen_text_input_frame = ttk.Frame(fullscreen_detection_frame)
    fullscreen_text_input_frame.pack(fill=tk.X, pady=(5, 0))
    
    ttk.Label(fullscreen_text_input_frame, text="检测区域:").pack(side=tk.LEFT, padx=(0, 5))
    app.fullscreen_region_text = ttk.Entry(fullscreen_text_input_frame)
    app.fullscreen_region_text.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
    
    app.set_fullscreen_region_btn = ttk.Button(
        fullscreen_text_input_frame,
        text="设置",
        command=lambda: set_fullscreen_region_from_text(app),
        width=5
    )
    app.set_fullscreen_region_btn.pack(side=tk.LEFT)
    
    app.manual_set_fullscreen_region_btn = ttk.Button(fullscreen_text_input_frame, text="手动划区", command=lambda: app.set_fullscreen_cover_region())
    app.manual_set_fullscreen_region_btn.pack(side=tk.LEFT, padx=(5, 0))
    
    # 白色像素阈值设置
    white_threshold_frame = ttk.Frame(fullscreen_detection_frame)
    white_threshold_frame.pack(fill=tk.X, pady=(5, 0))
    ttk.Label(white_threshold_frame, text="白色像素阈值:", width=15, anchor='w').pack(side=tk.LEFT, padx=(0, 5))
    app.white_threshold_var = tk.IntVar(value=app.white_pixel_threshold)
    white_scale = ttk.Scale(white_threshold_frame, from_=1, to=10000, variable=app.white_threshold_var, orient=tk.HORIZONTAL)
    white_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
    
    white_value_frame = ttk.Frame(white_threshold_frame)
    white_value_frame.pack(side=tk.LEFT)
    app.white_threshold_label = ttk.Label(white_value_frame, text=f"{app.white_pixel_threshold}", width=4)
    app.white_threshold_label.pack(side=tk.LEFT)
    app.white_threshold_entry = ttk.Entry(white_value_frame, width=5)
    app.white_threshold_entry.pack(side=tk.LEFT, padx=(2, 0))
    app.white_threshold_entry.insert(0, f"{app.white_pixel_threshold}")
    
    white_confirm_btn = ttk.Button(
        white_value_frame,
        text="✓",
        width=2,
        command=lambda: app.update_parameter_from_entry('white')
    )
    white_confirm_btn.pack(side=tk.LEFT, padx=(2, 0))
    
    white_scale.configure(command=lambda v: [
        app.update_white_threshold_label(v),
        save_parameters_to_cache(app)
    ])
    
    # 背景相似度阈值设置（移动到全屏覆盖检测设置中）
    similarity_threshold_frame = ttk.Frame(fullscreen_detection_frame)
    similarity_threshold_frame.pack(fill=tk.X, pady=(5, 0))
    ttk.Label(similarity_threshold_frame, text="背景相似度阈值:", width=15, anchor='w').pack(side=tk.LEFT, padx=(0, 5))
    
    # 创建相似度阈值变量
    app.similarity_threshold_var = tk.DoubleVar(value=app.background_similarity_threshold)
    similarity_scale = ttk.Scale(
        similarity_threshold_frame, 
        from_=0.5, 
        to=1.0, 
        variable=app.similarity_threshold_var, 
        orient=tk.HORIZONTAL
    )
    similarity_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
    
    similarity_value_frame = ttk.Frame(similarity_threshold_frame)
    similarity_value_frame.pack(side=tk.LEFT)
    app.similarity_threshold_label = ttk.Label(similarity_value_frame, text=f"{app.background_similarity_threshold:.2f}", width=4)
    app.similarity_threshold_label.pack(side=tk.LEFT)
    app.similarity_threshold_entry = ttk.Entry(similarity_value_frame, width=5)
    app.similarity_threshold_entry.pack(side=tk.LEFT, padx=(2, 0))
    app.similarity_threshold_entry.insert(0, f"{app.background_similarity_threshold:.2f}")
    
    similarity_confirm_btn = ttk.Button(
        similarity_value_frame,
        text="✓",
        width=2,
        command=lambda: app.update_parameter_from_entry('similarity')
    )
    similarity_confirm_btn.pack(side=tk.LEFT, padx=(2, 0))
    
    similarity_scale.configure(command=lambda v: [
        app.update_similarity_threshold_label(v),
        save_parameters_to_cache(app)
    ])
    
    # 3. 警报与显示设置
    alert_display_frame = ttk.LabelFrame(custom_params_frame, text="警报与显示设置", padding="5")
    alert_display_frame.pack(fill=tk.X, pady=(0, 10))
    
    # 预警时显示区域框
    show_region_frame = ttk.Frame(alert_display_frame)
    show_region_frame.pack(fill=tk.X, pady=(0, 5))
    
    app.show_region_overlay_checkbox = ttk.Checkbutton(
        show_region_frame,
        text="预警时显示区域框",
        variable=app.show_region_overlay_var,
        command=lambda: save_parameters_to_cache(app)
    )
    app.show_region_overlay_checkbox.pack(side=tk.LEFT)
    
    # === 新增：预警时弹出窗口复选框 ===
    alert_popup_frame = ttk.Frame(alert_display_frame)
    alert_popup_frame.pack(fill=tk.X, pady=(5, 0))
    
    app.alert_popup_checkbox = ttk.Checkbutton(
        alert_popup_frame,
        text="预警时弹出窗口",
        variable=app.alert_popup_window_var,
        command=lambda: save_parameters_to_cache(app)
    )
    app.alert_popup_checkbox.pack(side=tk.LEFT)
    ttk.Label(alert_popup_frame, text="启用后，预警时即使窗口在托盘也会强制弹出主窗口", foreground='gray').pack(side=tk.LEFT, padx=(10, 0))
    
    # 检测间隔设置
    interval_frame = ttk.Frame(alert_display_frame)
    interval_frame.pack(fill=tk.X, pady=(5, 0))
    ttk.Label(interval_frame, text="检测间隔(秒):", width=15, anchor='w').pack(side=tk.LEFT, padx=(0, 5))
    app.interval_var = tk.DoubleVar(value=app.check_interval)
    interval_scale = ttk.Scale(interval_frame, from_=0.1, to=2.0, variable=app.interval_var, orient=tk.HORIZONTAL)
    interval_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
    
    interval_value_frame = ttk.Frame(interval_frame)
    interval_value_frame.pack(side=tk.LEFT)
    app.interval_label = ttk.Label(interval_value_frame, text=f"{app.check_interval:.1f}", width=4)
    app.interval_label.pack(side=tk.LEFT)
    app.interval_entry = ttk.Entry(interval_value_frame, width=5)
    app.interval_entry.pack(side=tk.LEFT, padx=(2, 0))
    app.interval_entry.insert(0, f"{app.check_interval:.1f}")
    
    interval_confirm_btn = ttk.Button(
        interval_value_frame,
        text="✓",
        width=2,
        command=lambda: app.update_parameter_from_entry('interval')
    )
    interval_confirm_btn.pack(side=tk.LEFT, padx=(2, 0))
    
    interval_scale.configure(command=lambda v: [
        app.update_interval_label(v),
        save_parameters_to_cache(app)
    ])
    
    # 暂停预警时长设置
    pause_duration_frame = ttk.Frame(alert_display_frame)
    pause_duration_frame.pack(fill=tk.X, pady=(5, 0))
    ttk.Label(pause_duration_frame, text="暂停预警时长(分):", width=15, anchor='w').pack(side=tk.LEFT, padx=(0, 5))
    app.pause_duration_scale = ttk.Scale(pause_duration_frame, from_=60, to=300, variable=app.pause_duration_var, orient=tk.HORIZONTAL)
    app.pause_duration_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
    
    pause_value_frame = ttk.Frame(pause_duration_frame)
    pause_value_frame.pack(side=tk.LEFT)
    total_seconds = app.pause_duration_var.get()
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    app.pause_duration_label = ttk.Label(pause_value_frame, text=f"{minutes}:{seconds:02d}", width=6)
    app.pause_duration_label.pack(side=tk.LEFT)
    app.pause_duration_scale.configure(command=lambda v: [
        app.update_pause_duration_label(v),
        save_parameters_to_cache(app)
    ])
    
    # ==================== 界面设置子分页内容 ====================
    app.tray_checkbox = ttk.Checkbutton(
        interface_settings_frame,
        text="任务栏待机",
        variable=app.minimize_to_tray_enabled,
        command=lambda: app.on_tray_setting_change()
    )
    app.tray_checkbox.pack(anchor='w')
    ttk.Label(interface_settings_frame, text="勾选后，点击关闭按钮将最小化到任务栏托盘。", foreground='gray').pack(anchor='w', padx=(20, 0), pady=(2, 0))
    
    app.show_log_checkbox = ttk.Checkbutton(
        interface_settings_frame,
        text="是否显示日志",
        variable=app.show_log_enabled,
        command=lambda: app.on_show_log_setting_change()
    )
    app.show_log_checkbox.pack(anchor='w', pady=(10, 0))
    ttk.Label(interface_settings_frame, text="勾选后，状态信息区域会显示日志和截图。", foreground='gray').pack(anchor='w', padx=(20, 0), pady=(2, 0))
    
    # 注意：预警时显示区域框复选框已移动到自定义参数页面的警报与显示设置中
    
    # ==================== 高级设置子分页内容 ====================
    app.notification_checkbox = ttk.Checkbutton(
        advanced_settings_frame,
        text="后台结束工作提示",
        variable=app.background_exit_notification_enabled,
        command=lambda: save_parameters_to_cache(app)
    )
    app.notification_checkbox.pack(anchor='w')
    ttk.Label(advanced_settings_frame, text="勾选后，后台运行时程序结束会发送通知。", foreground='gray').pack(anchor='w', padx=(20, 0), pady=(2, 0))
    
    # 添加其他高级设置选项...
    cache_management_frame = ttk.Frame(advanced_settings_frame)
    cache_management_frame.pack(fill=tk.X, pady=(20, 0))
    
    clear_cache_btn = ttk.Button(
        cache_management_frame,
        text="清除所有缓存",
        command=lambda: clear_all_cache(app)
    )
    clear_cache_btn.pack(side=tk.LEFT, padx=(0, 10))
    
    reset_settings_btn = ttk.Button(
        cache_management_frame,
        text="恢复默认设置",
        command=lambda: reset_to_defaults(app)
    )
    reset_settings_btn.pack(side=tk.LEFT)
    
    # ==================== 初始化 ====================
    log_message(app, "系统初始化完成")
    log_message(app, f"当前工作目录: {app.current_directory}")
    
    # 创建区域覆盖层管理器实例
    app.region_overlay = RegionOverlayWindow(app)
    # === 新增：创建全屏覆盖区域覆盖层管理器实例 ===
    app.fullscreen_overlay = FullscreenCoverOverlayWindow(app)
    
    style = ttk.Style()
    style.configure('Green.TButton', foreground='green')
    style.configure('Red.TButton', foreground='red')
    style.configure('Gray.TButton', foreground='gray')



# 新增的缓存管理函数
def clear_all_cache(app):
    try:
        cache_files = ["ZoneCache.txt", "ParameterCache.txt"]
        for cache_file in cache_files:
            file_path = os.path.join(app.current_directory, cache_file)
            if os.path.exists(file_path):
                os.remove(file_path)
        app.log_message("✅ 所有缓存文件已清除")
        messagebox.showinfo("成功", "所有缓存文件已清除")
    except Exception as e:
        app.log_message(f"❌ 清除缓存失败: {e}")
        messagebox.showerror("错误", f"清除缓存失败: {e}")

def reset_to_defaults(app):
    try:
        # 弹出确认对话框
        result = messagebox.askyesno(
            "确认恢复默认设置",
            "确定要恢复所有设置为默认值吗？\n\n"
            "这将重置：\n"
            "• 所有参数设置为默认值\n"
            "• 清除捕捉区域设置\n"
            "• 重置窗口位置和大小\n\n"
            "此操作不可撤销！"
        )
        
        if not result:
            return
        
        # 重置参数到默认值
        app.check_interval = 0.5
        app.red_pixel_threshold = 3
        app.background_similarity_threshold = 0.95  # 默认相似度阈值
        app.white_pixel_threshold = 1000  # 默认白色像素阈值
        app.anti_fullscreen_enabled = False  # 默认关闭防全屏覆盖
        app.alert_popup_window_enabled = True  # === 新增：默认开启预警时弹出窗口 ===
        app.minimize_to_tray_enabled.set(False)
        app.background_exit_notification_enabled.set(False)
        app.show_log_enabled.set(True)
        app.pause_duration_var.set(60)
        app.show_region_overlay_var.set(False)
        
        # 清除区域设置
        app.capture_region = None
        app.fullscreen_cover_region = None
        if hasattr(app, 'region_text') and app.region_text:
            app.region_text.delete(0, tk.END)
        if hasattr(app, 'fullscreen_region_text') and app.fullscreen_region_text:
            app.fullscreen_region_text.delete(0, tk.END)
        
        # 重置窗口大小和位置
        app.root.geometry("1050x761")
        
        # 更新UI控件
        app.interval_var.set(app.check_interval)
        app.red_threshold_var.set(app.red_pixel_threshold)
        if hasattr(app, 'similarity_threshold_var'):
            app.similarity_threshold_var.set(app.background_similarity_threshold)
        if hasattr(app, 'white_threshold_var'):
            app.white_threshold_var.set(app.white_pixel_threshold)
        if hasattr(app, 'anti_fullscreen_var'):
            app.anti_fullscreen_var.set(app.anti_fullscreen_enabled)
        if hasattr(app, 'alert_popup_window_var'):
            app.alert_popup_window_var.set(app.alert_popup_window_enabled)  # === 新增：更新预警时弹出窗口变量 ===
        app.interval_label.configure(text=f"{app.check_interval:.1f}")
        app.red_threshold_label.configure(text=f"{app.red_pixel_threshold}")
        if hasattr(app, 'similarity_threshold_label'):
            app.similarity_threshold_label.configure(text=f"{app.background_similarity_threshold:.2f}")
        if hasattr(app, 'white_threshold_label'):
            app.white_threshold_label.configure(text=f"{app.white_pixel_threshold}")
        
        # 更新输入框
        if hasattr(app, 'similarity_threshold_entry') and app.similarity_threshold_entry:
            app.similarity_threshold_entry.delete(0, tk.END)
            app.similarity_threshold_entry.insert(0, f"{app.background_similarity_threshold:.2f}")
        if hasattr(app, 'white_threshold_entry') and app.white_threshold_entry:
            app.white_threshold_entry.delete(0, tk.END)
            app.white_threshold_entry.insert(0, f"{app.white_pixel_threshold}")
        
        # 更新复选框状态
        app.tray_checkbox.state(['!selected'])
        app.notification_checkbox.state(['!selected'])
        app.show_log_checkbox.state(['selected'])
        app.show_region_overlay_checkbox.state(['!selected'])
        if hasattr(app, 'anti_fullscreen_checkbox'):
            app.anti_fullscreen_checkbox.state(['!selected'])
        if hasattr(app, 'alert_popup_checkbox'):
            app.alert_popup_checkbox.state(['selected'])  # === 新增：默认选中预警时弹出窗口 ===
        
        # 更新暂停时长显示
        app.update_pause_duration_label(app.pause_duration_var.get())
        
        # 清除状态日志
        if hasattr(app, 'status_text') and app.status_text:
            app.status_text.delete(1.0, tk.END)
        
        # 隐藏区域覆盖框（如果正在显示）
        if hasattr(app, 'region_overlay'):
            app.region_overlay.hide()
        if hasattr(app, 'fullscreen_overlay'):
            app.fullscreen_overlay.hide()
        
        # 停止监控（如果正在运行）
        if app.is_monitoring:
            app.toggle_monitoring()
        
        # 清除背景模板显示
        for i in range(3):
            if hasattr(app, 'background_canvases') and i < len(app.background_canvases):
                app.background_canvases[i].delete("all")
                app.background_canvases[i].create_text(
                    app.background_canvases[i].winfo_width() // 2,
                    app.background_canvases[i].winfo_height() // 2,
                    text=f"无背景 {i+1}",
                    fill="white"
                )
            if hasattr(app, 'background_templates'):
                app.background_templates[i] = None
        
        # 清除实时显示
        if hasattr(app, 'display_canvas') and app.display_canvas:
            app.display_canvas.delete("all")
        
        # 保存设置到缓存（使用默认值）
        from config_manager import save_parameters_to_cache, save_region_to_cache, save_window_size_to_cache
        save_parameters_to_cache(app)
        save_window_size_to_cache(app)
        
        app.log_message("✅ 已恢复所有默认设置")
        app.log_message("✅ 捕捉区域已清除")
        app.log_message("✅ 窗口大小已重置")
        app.log_message("ℹ️  请重新设置捕捉区域开始使用")
        
        messagebox.showinfo("成功", "所有设置已恢复为默认值！\n\n请重新设置捕捉区域。")
        
    except Exception as e:
        app.log_message(f"❌ 恢复默认设置失败: {e}")
        messagebox.showerror("错误", f"恢复默认设置失败: {e}")
