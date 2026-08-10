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


def _region_from_drag(start_x, start_y, end_x, end_y, origin_x=0, origin_y=0):
    """把窗口内的拖拽坐标换算成虚拟屏幕绝对坐标区域 (x, y, w, h)。

    event.x/y 是相对选择窗口的坐标；选择窗口原点被定位在目标屏幕的
    左上角（可能是负值，如副屏在主屏左侧），必须加上原点偏移才能得到
    mss 截图所用的虚拟屏幕绝对坐标。
    """
    x1 = min(start_x, end_x) + origin_x
    y1 = min(start_y, end_y) + origin_y
    x2 = max(start_x, end_x) + origin_x
    y2 = max(start_y, end_y) + origin_y
    return x1, y1, x2 - x1, y2 - y1


def resolve_monitor_with_source(app):
    """解析预警设置所选屏幕，返回 ``(monitor, source)``。

    - ``source == "id"``: 按 ``app.monitor_id``（mss unique_id）匹配到物理屏幕
    - ``source == "index"``: 标识缺失或未匹配，按 ``app.monitor_index`` 回退
    - 均失败返回 ``(None, None)``，调用方回退到主屏幕全屏选择器
    """
    monitor_id = getattr(app, "monitor_id", None)
    index = int(getattr(app, "monitor_index", 0))
    if monitor_id is None and index < 0:
        return None, None
    try:
        monitors = app.screen_capture.get_monitors()
    except Exception:
        return None, None

    target = None
    source = None
    if monitor_id:
        for mon in monitors:
            if str(mon.get("unique_id", "")) == str(monitor_id):
                target = mon
                source = "id"
                break
    if target is None and 0 <= index < len(monitors):
        target = monitors[index]
        source = "index"
    if target is None:
        return None, None
    if not target or int(target.get("width", 0)) <= 0 or int(target.get("height", 0)) <= 0:
        return None, source
    return target, source


def get_target_monitor(app):
    """返回预警设置所选屏幕的虚拟屏幕矩形（dict），解析失败时返回 None。

    优先按 ``monitor_id`` 匹配物理屏幕（拔插后序号漂移也能对上），
    再按 ``monitor_index`` 回退（0=主屏幕）。
    """
    mon, _ = resolve_monitor_with_source(app)
    return mon


def resolve_monitor_index(app):
    """返回当前屏幕枚举中应显示在下拉框里的序号，优先按 monitor_id 匹配。"""
    monitor_id = getattr(app, "monitor_id", None)
    if monitor_id:
        try:
            monitors = app.screen_capture.get_monitors()
        except Exception:
            monitors = []
        for i, mon in enumerate(monitors):
            if str(mon.get("unique_id", "")) == str(monitor_id):
                return i
    return int(getattr(app, "monitor_index", 0))


def get_monitor_display_names(app):
    """返回预警屏幕下拉框的显示标签列表（与 get_monitors() 索引一致）。"""
    try:
        monitors = app.screen_capture.get_monitors()
    except Exception:
        monitors = []
    names = []
    primary_index = None
    for i, mon in enumerate(monitors):
        if int(mon.get("left", 1)) == 0 and int(mon.get("top", 1)) == 0:
            primary_index = i
        label = f"屏幕 {i + 1}"
        if primary_index == i:
            label += "（主屏幕）"
        names.append(label)
    if not names:
        names = ["屏幕 1（主屏幕）"]
    return names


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
        # 居中显示在预警设置所选的屏幕上
        mon = get_target_monitor(parent_system)
        if mon:
            center_x = mon["left"] + mon["width"] // 2
            center_y = mon["top"] + mon["height"] // 2
            self.window.geometry(f"400x200+{center_x - 200}+{center_y - 100}")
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
        # 默认 -fullscreen 只覆盖主屏幕；选了其他屏幕时改为无边框窗口
        # 覆盖该屏幕的虚拟屏幕矩形（坐标与截图服务一致，支持负坐标）。
        mon, source = resolve_monitor_with_source(parent_system)
        if getattr(parent_system, "monitor_id", None) and source != "id":
            # 保存的屏幕标识没匹配上：明确告知，避免静默监视错误屏幕
            if mon is None:
                parent_system.log_message("预警屏幕未找到，已回退到主屏幕")
            else:
                parent_system.log_message("预警屏幕标识未找到，已按序号回退")
        if mon:
            self.root.overrideredirect(True)
            self.root.geometry(
                f"{mon['width']}x{mon['height']}+{mon['left']}+{mon['top']}"
            )
            self.root.attributes("-topmost", True)
            self._origin_x = int(mon["left"])
            self._origin_y = int(mon["top"])
        else:
            self.root.attributes("-fullscreen", True)
            # 主屏全屏: 窗口原点即虚拟屏幕原点
            self._origin_x = 0
            self._origin_y = 0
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
            x1, y1, width, height = _region_from_drag(
                self.start_x, self.start_y, event.x, event.y,
                self._origin_x, self._origin_y,
            )
            x2 = x1 + width
            y2 = y1 + height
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
