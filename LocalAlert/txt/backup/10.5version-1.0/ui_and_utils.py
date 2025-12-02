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
# 新增：区域覆盖层窗口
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
        # === 修改点：将 outline='red' 改为 outline='green' ===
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
# Region Selector (略，保持不变)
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
# ----------------------------
# Tray Icon Handler (动态菜单 + 双击唤起)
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
    # ✅ 关键修改：将“显示窗口”设为 default=True → 双击图标即触发
    if app.is_monitoring:
        menu = (
            item('显示窗口', on_show, default=True),  # ← 这里加了 default=True
            item('停止预警', on_stop),
            item('退出', on_quit)
        )
    else:
        menu = (
            item('显示窗口', on_show, default=True),  # ← 这里也加了 default=True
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
def save_parameters_to_cache(app):
    from config_manager import save_parameters_to_cache as _save
    _save(app)
# ----------------------------
# UI Setup
# ----------------------------
def setup_ui(app):
    custom_title_bar = tk.Frame(app.root, bg='lightgray', height=30, relief='raised', bd=1)
    custom_title_bar.pack(side=tk.TOP, fill=tk.X)
    custom_title_bar.pack_propagate(False)
    topmost_btn = tk.Button(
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
    topmost_btn.pack(side=tk.LEFT, padx=2, pady=2)
    title_label = tk.Label(custom_title_bar, text="窗口置顶，点击左侧按钮", bg='lightgray', font=("Arial", 10))
    title_label.pack(side=tk.LEFT, padx=10, pady=5)
    notebook = ttk.Notebook(app.root)
    notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
    alert_main_frame = ttk.Frame(notebook, padding="5")
    notebook.add(alert_main_frame, text='预警主页')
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
    log_message(app, "系统初始化完成")
    log_message(app, f"当前工作目录: {app.current_directory}")
    
    # === 新增：创建区域覆盖层管理器实例 ===
    app.region_overlay = RegionOverlayWindow(app)

    custom_params_frame = ttk.Frame(notebook, padding="5")
    notebook.add(custom_params_frame, text='自定义参数')
    text_input_frame = ttk.Frame(custom_params_frame)
    text_input_frame.pack(fill=tk.X, pady=(0, 5))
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
    config_frame = ttk.LabelFrame(custom_params_frame, text="预警阈值设置", padding="5")
    config_frame.pack(fill=tk.X, pady=(0, 5))
    interval_frame = ttk.Frame(config_frame)
    interval_frame.pack(fill=tk.X, pady=(0, 2))
    ttk.Label(interval_frame, text="检测间隔(秒):", width=12, anchor='w').pack(side=tk.LEFT, padx=(0, 5))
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
    red_threshold_frame = ttk.Frame(config_frame)
    red_threshold_frame.pack(fill=tk.X, pady=(0, 2))
    ttk.Label(red_threshold_frame, text="红色像素阈值:", width=12, anchor='w').pack(side=tk.LEFT, padx=(0, 5))
    app.red_threshold_var = tk.IntVar(value=app.red_pixel_threshold)
    # === 修改点 1: 将滑块范围从 to=50 改为 to=1000 ===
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
    pause_duration_frame = ttk.Frame(config_frame)
    pause_duration_frame.pack(fill=tk.X, pady=(0, 2))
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
    settings_frame = ttk.Frame(notebook, padding="10")
    notebook.add(settings_frame, text='软件设置')
    app.tray_checkbox = ttk.Checkbutton(
        settings_frame,
        text="任务栏待机",
        variable=app.minimize_to_tray_enabled,
        command=lambda: app.on_tray_setting_change()
    )
    app.tray_checkbox.pack(anchor='w')
    ttk.Label(settings_frame, text="勾选后，点击关闭按钮将最小化到任务栏托盘。", foreground='gray').pack(anchor='w', padx=(20, 0), pady=(2, 0))
    app.notification_checkbox = ttk.Checkbutton(
        settings_frame,
        text="后台结束工作提示",
        variable=app.background_exit_notification_enabled,
        command=lambda: save_parameters_to_cache(app)
    )
    app.notification_checkbox.pack(anchor='w', pady=(10, 0))
    ttk.Label(settings_frame, text="勾选后，后台运行时程序结束会发送通知。", foreground='gray').pack(anchor='w', padx=(20, 0), pady=(2, 0))
    app.show_log_checkbox = ttk.Checkbutton(
        settings_frame,
        text="是否显示日志",
        variable=app.show_log_enabled,
        command=lambda: app.on_show_log_setting_change()
    )
    app.show_log_checkbox.pack(anchor='w', pady=(10, 0))
    ttk.Label(settings_frame, text="勾选后，状态信息区域会显示日志和截图。", foreground='gray').pack(anchor='w', padx=(20, 0), pady=(2, 0))
    
    # === 新增：预警时显示区域框 复选框 ===
    app.show_region_overlay_var = tk.BooleanVar(value=False)
    app.show_region_overlay_checkbox = ttk.Checkbutton(
        settings_frame,
        text="预警时显示区域框",
        variable=app.show_region_overlay_var,
        command=lambda: save_parameters_to_cache(app)
    )
    app.show_region_overlay_checkbox.pack(anchor='w', pady=(10, 0))
    ttk.Label(settings_frame, text="勾选后，预警运行时会在屏幕上显示捕捉区域边框。", foreground='gray').pack(anchor='w', padx=(20, 0), pady=(2, 0))

    style = ttk.Style()
    style.configure('Green.TButton', foreground='green')
    style.configure('Red.TButton', foreground='red')
    style.configure('Gray.TButton', foreground='gray')
