import tkinter as tk
from eve_aura.utils.safe import safe_call


class RegionOverlayWindow:
    """区域指示覆盖层，支持正向和反预警两种模式。"""

    def __init__(self, app, reverse=False):
        self.app = app
        self.reverse = reverse
        self.overlay_window = None
        self.current_mode = 'normal'

    @property
    def _region(self):
        if self.reverse:
            return getattr(self.app, "reverse_capture_region", None)
        return self.app.capture_region

    def show(self, mode='normal'):
        if self.overlay_window is not None:
            self.hide()

        region = self._region
        if not region:
            return

        x, y, w, h = region
        self.overlay_window = tk.Toplevel(self.app.root)
        self.overlay_window.overrideredirect(True)
        self.overlay_window.attributes('-topmost', True)
        self.overlay_window.attributes('-transparentcolor', 'black')
        self.overlay_window.geometry(f"{w}x{h}+{x}+{y}")

        canvas = tk.Canvas(self.overlay_window, bg='black', highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)

        self.current_mode = mode
        if self.reverse:
            outline_color = '#88CCFF'  # 浅蓝色
        else:
            outline_color = '#00DD44'  # 绿色

        canvas.create_rectangle(0, 0, w - 1, h - 1,
                               outline=outline_color, width=2)

    def hide(self):
        if self.overlay_window is not None:
            safe_call(self.overlay_window.destroy)
            self.overlay_window = None
            self.current_mode = 'normal'
