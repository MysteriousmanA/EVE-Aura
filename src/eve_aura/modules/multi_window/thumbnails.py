# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import tkinter as tk
from typing import Callable

from . import win32
from .config import ThumbnailConfiguration


def _tk_color(value: object, fallback: str) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        if "Name" in value:
            return str(value["Name"])
        try:
            return "#{:02x}{:02x}{:02x}".format(*(int(value[k]) for k in ("R", "G", "B")))
        except (KeyError, TypeError, ValueError):
            pass
    return fallback


def _geometry_text(value: tuple[int, int, int, int]) -> str:
    x, y, width, height = value
    return f"{width}x{height}{x:+d}{y:+d}"


class ThumbnailWindow:
    def __init__(
        self,
        root: tk.Misc,
        source: win32.WindowInfo,
        config: ThumbnailConfiguration,
        activate: Callable[[int], None],
        geometry_changed: Callable[[str, tuple[int, int, int, int]], None],
        minimize_all: Callable[[], None],
    ) -> None:
        self.source, self.config = source, config
        self._activate, self._geometry_changed = activate, geometry_changed
        self._minimize_all = minimize_all
        self._drag_origin: tuple[int, int, int, int] | None = None
        self.is_active = False
        self.window = tk.Toplevel(root, bg="black")
        self.window.title(source.title)
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", config.always_on_top)
        self.window.attributes("-alpha", config.opacity)
        position = config.get_thumbnail_location(source.title, config.login_location)
        self.window.geometry(_geometry_text((*position, *config.thumbnail_size)))
        self.window.minsize(*config.minimum_size)
        self.window.maxsize(*config.maximum_size)
        self.window.update_idletasks()
        self._dwm = win32.DwmThumbnail(self.window.winfo_id(), source.hwnd)
        self.border_strips = [tk.Frame(self.window, bd=0, highlightthickness=0) for _ in range(4)]
        self.title_label = tk.Label(
            self.window, text=source.title.removeprefix("EVE - "), bg="black",
            fg=_tk_color(config.title_font.get("ForeColor"), "orange"), bd=0,
        )
        self.menu = tk.Menu(self.window, tearoff=False)
        self.menu.add_command(label="最小化此客户端", command=lambda: win32.minimize_window(self.source.hwnd))
        self.menu.add_command(label="最小化全部客户端", command=self._minimize_all)
        for widget in (self.window, self.title_label, *self.border_strips):
            widget.bind("<Button-1>", self._left_click)
            widget.bind("<ButtonPress-3>", self._right_press)
            widget.bind("<B3-Motion>", self._right_drag)
            widget.bind("<ButtonRelease-3>", self._right_release)
        self.window.bind("<Configure>", self._configure)
        self.refresh()

    def update_source(self, source: win32.WindowInfo) -> None:
        self.source = source
        self.window.title(source.title)
        self.title_label.configure(text=source.title.removeprefix("EVE - "))

    def refresh(self) -> None:
        if not self.window.winfo_exists():
            return
        width, height = max(1, self.window.winfo_width()), max(1, self.window.winfo_height())
        border = max(1, min(self.config.highlight_thickness, width // 2, height // 2))
        color_value = (
            self.config.per_client_highlight.get(self.source.title, self.config.highlight_color)
            if self.is_active else self.config.border_color
        )
        color = _tk_color(color_value, "greenyellow" if self.is_active else "darkgray")
        self._dwm.update(0, 0, width, height)
        rectangles = (
            (0, 0, width, border), (0, height - border, width, border),
            (0, border, border, max(1, height - border * 2)),
            (width - border, border, border, max(1, height - border * 2)),
        )
        for strip, (x, y, w, h) in zip(self.border_strips, rectangles):
            strip.configure(bg=color)
            strip.place(x=x, y=y, width=w, height=h)
            strip.lift()
        if self.config.show_overlays:
            name = str(self.config.title_font.get("Name") or "Arial")
            size = round(float(self.config.title_font.get("Size", 14.25)))
            self.title_label.configure(font=(name, size))
            self.title_label.place(relx=0.5, rely=0.5, anchor="center")
            self.title_label.lift()
        else:
            self.title_label.place_forget()

    def set_active(self, active: bool, *, force: bool = False) -> None:
        if not force and active == self.is_active:
            return
        self.is_active = active
        self.window.attributes("-alpha", 1.0 if active else self.config.opacity)
        self.refresh()

    def set_visible(self, visible: bool) -> None:
        self.window.deiconify() if visible else self.window.withdraw()

    def apply_configuration(self) -> None:
        self.window.attributes("-topmost", self.config.always_on_top)
        x, y = self.config.get_thumbnail_location(
            self.source.title, (self.window.winfo_x(), self.window.winfo_y())
        )
        self.window.geometry(_geometry_text((x, y, *self.config.thumbnail_size)))
        self.refresh()

    def set_size(self, size: tuple[int, int]) -> None:
        self.window.geometry(_geometry_text((self.window.winfo_x(), self.window.winfo_y(), *size)))

    def _left_click(self, event: tk.Event) -> None:
        if event.state & 0x0004 and event.state & 0x0001:
            self.window.lower()
        elif event.state & 0x0004:
            win32.minimize_window(self.source.hwnd)
        else:
            self._activate(self.source.hwnd)

    def _right_press(self, event: tk.Event) -> None:
        self._drag_origin = (event.x_root, event.y_root, self.window.winfo_x(), self.window.winfo_y())

    def _right_drag(self, event: tk.Event) -> None:
        if self._drag_origin:
            sx, sy, wx, wy = self._drag_origin
            self.window.geometry(f"+{wx + event.x_root - sx}+{wy + event.y_root - sy}")

    def _right_release(self, event: tk.Event) -> None:
        if not self._drag_origin:
            return
        moved = abs(event.x_root - self._drag_origin[0]) + abs(event.y_root - self._drag_origin[1]) > 5
        self._drag_origin = None
        if moved:
            self._notify_geometry_changed()
        else:
            self.menu.tk_popup(event.x_root, event.y_root)

    def _configure(self, _event: tk.Event) -> None:
        self.refresh()
        self._notify_geometry_changed()

    def _notify_geometry_changed(self) -> None:
        geometry = (self.window.winfo_x(), self.window.winfo_y(),
                    self.window.winfo_width(), self.window.winfo_height())
        if geometry[2] > 1 and geometry[3] > 1:
            self._geometry_changed(self.source.title, geometry)

    def close(self) -> None:
        self._dwm.close()
        if self.window.winfo_exists():
            self.window.destroy()


class ThumbnailManager:
    def __init__(self, root: tk.Misc, config: ThumbnailConfiguration,
                 activate: Callable[[int], None],
                 on_geometry: Callable[[str, tuple[int, int, int, int]], None]) -> None:
        self.root, self.config = root, config
        self.activate, self.on_geometry = activate, on_geometry
        self.views: dict[int, ThumbnailWindow] = {}
        self.active_hwnd = 0

    def synchronize(self, windows: list[win32.WindowInfo]) -> None:
        current = {item.hwnd: item for item in windows}
        for hwnd in list(self.views):
            if hwnd not in current:
                self.views.pop(hwnd).close()
        for hwnd, info in current.items():
            if hwnd not in self.views:
                self.views[hwnd] = ThumbnailWindow(
                    self.root, info, self.config, self.activate, self.on_geometry, self.minimize_all
                )
            elif self.views[hwnd].source.title != info.title:
                self.views[hwnd].update_source(info)
        self.update_visibility()
        self.update_active_state(force=True)

    def update_visibility(self) -> None:
        for view in self.views.values():
            view.set_visible(not self.config.is_disabled(view.source.title))

    def update_active_state(self, *, force: bool = False) -> None:
        foreground = win32.get_foreground_window()
        active_hwnd = foreground if foreground in self.views else self.active_hwnd
        if not force and active_hwnd == self.active_hwnd:
            return
        self.active_hwnd = active_hwnd
        for hwnd, view in self.views.items():
            view.set_active(hwnd == self.active_hwnd, force=force)

    def apply_configuration(self) -> None:
        for view in self.views.values():
            view.apply_configuration()

    def apply_size(self, size: tuple[int, int], excluded_title: str) -> None:
        for view in self.views.values():
            if view.source.title != excluded_title:
                view.set_size(size)

    def minimize_all(self) -> None:
        for hwnd in self.views:
            win32.minimize_window(hwnd)

    def close(self) -> None:
        for view in list(self.views.values()):
            view.close()
        self.views.clear()
