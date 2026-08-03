# -*- coding: utf-8 -*-
import math
import tkinter as tk
from tkinter import ttk

from eve_aura.utils.fonts import scaled_font


class LineEditWindow:
    """Fullscreen edit window with transparent background"""

    def __init__(self, parent, line, on_apply, screen_capture=None):
        self.parent = parent
        self.line = line
        self.on_apply = on_apply
        if screen_capture is None:
            from eve_aura.services.screen_capture import ScreenCapture
            screen_capture = ScreenCapture()
        self.screen_capture = screen_capture
        self.line_type = line.get("type", "horizontal")
        self.start = tuple(line["start"])
        self.end = tuple(line["end"])

        self.window = tk.Toplevel(parent)
        import tkinter.font as tkfont
        tkfont.nametofont("TkDefaultFont").configure(family="Microsoft YaHei", size=12)
        self.window.title("Edit Line")
        self.window.attributes("-topmost", True)
        self.window.overrideredirect(True)
        self.window.attributes("-alpha", 0.3)
        self.window.configure(bg="black")

        self.monitor = self._pick_monitor()
        self.offset_x = self.monitor["left"]
        self.offset_y = self.monitor["top"]
        self.screen_w = self.monitor["width"]
        self.screen_h = self.monitor["height"]

        self.window.geometry(f"{self.screen_w}x{self.screen_h}+{self.offset_x}+{self.offset_y}")

        self.canvas = tk.Canvas(
            self.window,
            width=self.screen_w,
            height=self.screen_h,
            bg="black",
            highlightthickness=0,
            cursor="cross",
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.drag_mode = None
        self.last_pos = None

        self._draw()
        self._draw_overlay_ui()

        self.canvas.bind("<Button-1>", self._on_down)
        self.canvas.bind("<B1-Motion>", self._on_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_up)
        self.window.bind("<Escape>", lambda e: self.window.destroy())
        self.window.bind("<Return>", lambda e: self._save())
        self.window.bind("<BackSpace>", lambda e: self.window.destroy())

    def _pick_monitor(self):
        try:
            monitors = self.screen_capture.get_monitors()
            x, y = self.start
            for mon in monitors:
                if (
                    mon["left"] <= x < mon["left"] + mon["width"]
                    and mon["top"] <= y < mon["top"] + mon["height"]
                ):
                    return mon
        except Exception:
            pass
        return {
            "left": 0,
            "top": 0,
            "width": self.window.winfo_screenwidth(),
            "height": self.window.winfo_screenheight(),
        }

    def _draw_overlay_ui(self):
        self.save_btn = self.canvas.create_rectangle(
            self.screen_w - 180, 10, self.screen_w - 100, 40,
            fill="#2563eb", outline="", tags="ui",
        )
        self.save_txt = self.canvas.create_text(
            self.screen_w - 140, 25, text="SAVE",
            fill="white", font=scaled_font(0.75, bold=True), tags="ui",
        )
        self.cancel_btn = self.canvas.create_rectangle(
            self.screen_w - 90, 10, self.screen_w - 10, 40,
            fill="#374151", outline="", tags="ui",
        )
        self.cancel_txt = self.canvas.create_text(
            self.screen_w - 50, 25, text="CANCEL",
            fill="white", font=scaled_font(0.75, bold=True), tags="ui",
        )

        self.canvas.tag_bind(self.save_btn, "<Button-1>", lambda e: self._save())
        self.canvas.tag_bind(self.save_txt, "<Button-1>", lambda e: self._save())
        self.canvas.tag_bind(self.cancel_btn, "<Button-1>", lambda e: self.window.destroy())
        self.canvas.tag_bind(self.cancel_txt, "<Button-1>", lambda e: self.window.destroy())

    def _draw(self):
        self.canvas.delete("line")
        self.canvas.delete("handle")

        x1, y1 = self.start[0] - self.offset_x, self.start[1] - self.offset_y
        x2, y2 = self.end[0] - self.offset_x, self.end[1] - self.offset_y
        self.canvas.create_line(
            x1, y1, x2, y2,
            fill="#00d0ff", width=3, capstyle=tk.ROUND, tags="line",
        )

        r = 5
        self.canvas.create_oval(
            x1 - r, y1 - r, x1 + r, y1 + r,
            fill="#ef4444", outline="", tags="handle",
        )
        self.canvas.create_oval(
            x2 - r, y2 - r, x2 + r, y2 + r,
            fill="#ef4444", outline="", tags="handle",
        )

        self.canvas.tag_raise("ui")

    def _hit_handle(self, x, y, hx, hy):
        return math.hypot(x - hx, y - hy) <= 12

    def _on_down(self, event):
        x1, y1 = self.start[0] - self.offset_x, self.start[1] - self.offset_y
        x2, y2 = self.end[0] - self.offset_x, self.end[1] - self.offset_y

        if self._hit_handle(event.x, event.y, x1, y1):
            self.drag_mode = "h1"
        elif self._hit_handle(event.x, event.y, x2, y2):
            self.drag_mode = "h2"
        else:
            tol = 8
            if self.line_type == "horizontal":
                if (
                    abs(event.y - y1) <= tol
                    and min(x1, x2) - tol <= event.x <= max(x1, x2) + tol
                ):
                    self.drag_mode = "line"
            else:
                if (
                    abs(event.x - x1) <= tol
                    and min(y1, y2) - tol <= event.y <= max(y1, y2) + tol
                ):
                    self.drag_mode = "line"

        self.last_pos = (event.x, event.y)

    def _on_move(self, event):
        if not self.drag_mode:
            return

        dx = event.x - self.last_pos[0]
        dy = event.y - self.last_pos[1]

        x1, y1 = self.start
        x2, y2 = self.end

        if self.drag_mode == "line":
            self.start = (x1 + dx, y1 + dy)
            self.end = (x2 + dx, y2 + dy)
        elif self.drag_mode == "h1":
            if self.line_type == "horizontal":
                self.start = (event.x + self.offset_x, y1)
            else:
                self.start = (x1, event.y + self.offset_y)
        elif self.drag_mode == "h2":
            if self.line_type == "horizontal":
                self.end = (event.x + self.offset_x, y2)
            else:
                self.end = (x2, event.y + self.offset_y)

        self.last_pos = (event.x, event.y)
        self._draw()

    def _on_up(self, event):
        self.drag_mode = None

    def _save(self):
        s = (int(round(self.start[0])), int(round(self.start[1])))
        e = (int(round(self.end[0])), int(round(self.end[1])))
        self.on_apply(s, e)
        self.window.destroy()
