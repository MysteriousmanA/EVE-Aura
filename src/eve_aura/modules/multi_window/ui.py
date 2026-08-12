# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser, messagebox, ttk
from typing import Callable

from .config import CycleGroup, ThumbnailConfiguration


class MultiWindowView(ttk.Frame):
    def __init__(self, parent: tk.Misc, config: ThumbnailConfiguration,
                 apply_callback: Callable[[], None]) -> None:
        # Keep this page deliberately compact: unlike the original standalone
        # settings window it shares Aura's content area with the sidebar.
        super().__init__(parent, padding=4)
        self.config, self._apply_callback = config, apply_callback
        self.vars: dict[str, tk.Variable] = {}
        self._client_titles: list[str] = []
        self._cycle_drag_index: int | None = None

        # Pin the action bar before packing the expandable content. This is
        # the same reservation order used by the shell's force-quit button:
        # the notebook receives only the space left above the button, so the
        # action remains visible even when the main window is very short.
        action_bar = ttk.Frame(self)
        action_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(4, 0))
        self.apply_button = ttk.Button(
            action_bar,
            text="应用设置",
            command=self.apply,
        )
        self.apply_button.pack(side=tk.RIGHT)

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 4))
        ttk.Label(header, text="EVE 多开窗口", font=("Microsoft YaHei UI", 10, "bold")).pack(side="left")
        self.status = ttk.Label(header, text="正在等待 EVE 客户端…")
        self.status.pack(side="right")
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)
        self.notebook = notebook
        self._general_tab()
        self._appearance_tab()
        self._cycle_tab()

    def _tab(self, title: str) -> ttk.Frame:
        tab = ttk.Frame(self.notebook, padding=7)
        self.notebook.add(tab, text=title)
        return tab

    def _bool(self, tab: ttk.Frame, label: str, key: str, value: bool) -> None:
        var = tk.BooleanVar(self, value=value)
        self.vars[key] = var
        ttk.Checkbutton(tab, text=label, variable=var).pack(anchor="w", pady=2)

    def _spin(self, tab: ttk.Frame, label: str, key: str, value: int | float,
              minimum: int, maximum: int) -> None:
        row = ttk.Frame(tab)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=label).pack(side="left")
        var = tk.DoubleVar(self, value=value) if isinstance(value, float) else tk.IntVar(self, value=value)
        self.vars[key] = var
        ttk.Spinbox(row, textvariable=var, from_=minimum, to=maximum, width=6).pack(side="right")

    def _entry(self, tab: ttk.Frame, label: str, key: str) -> None:
        row = ttk.Frame(tab)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=label).pack(side="left")
        var = tk.StringVar(self)
        self.vars[key] = var
        ttk.Entry(row, textvariable=var, width=16).pack(side="right")

    def _general_tab(self) -> None:
        tab = self._tab("常规")
        self._bool(tab, "预览窗口始终置顶", "always_on_top", self.config.always_on_top)
        self._bool(tab, "显示客户端名称", "show_overlays", self.config.show_overlays)
        ttk.Label(
            tab,
            text="左键：激活  ·  Ctrl+左键：最小化  ·  Ctrl+Shift+左键：下沉\n"
                 "右键拖动：移动预览  ·  右键单击：最小化菜单",
        ).pack(anchor="w", pady=(5, 0))

    def _appearance_tab(self) -> None:
        tab = self._tab("外观")
        self._spin(tab, "非活动预览不透明度（%）", "opacity_percent", int(self.config.opacity * 100), 20, 100)
        self._spin(tab, "缩略图宽度", "thumbnail_width", self.config.thumbnail_size[0], 100, 960)
        self._spin(tab, "缩略图高度", "thumbnail_height", self.config.thumbnail_size[1], 50, 540)
        self._spin(tab, "标题字号", "title_font_size", float(self.config.title_font.get("Size", 14.25)), 6, 72)
        self._spin(tab, "边框粗细", "highlight_thickness", self.config.highlight_thickness, 1, 6)
        ttk.Button(tab, text="普通客户端边框颜色", command=lambda: self._choose_color(False)).pack(anchor="w", pady=(7, 2))
        ttk.Button(tab, text="活动客户端边框颜色", command=lambda: self._choose_color(True)).pack(anchor="w", pady=2)

    def _cycle_tab(self) -> None:
        tab = self._tab("快捷切换")
        top = ttk.Frame(tab)
        top.pack(fill="x")
        self.cycle_select = ttk.Combobox(top, state="readonly")
        self.cycle_select.pack(side="left", fill="x", expand=True)
        self.cycle_select.bind("<<ComboboxSelected>>", lambda _e: self._show_cycle())
        ttk.Button(top, text="新增", command=self._add_cycle).pack(side="left", padx=2)
        ttk.Button(top, text="删除", command=self._delete_cycle).pack(side="left")
        self._entry(tab, "说明", "cycle_description")
        self._entry(tab, "向前热键（逗号分隔）", "cycle_forward")
        self._entry(tab, "向后热键（逗号分隔）", "cycle_backward")
        ttk.Label(tab, text="循环内客户端（双击移除，可拖动排序）").pack(anchor="w", pady=(5, 2))
        self.cycle_clients = tk.Listbox(tab, height=4)
        self.cycle_clients.pack(fill="x")
        self.cycle_clients.bind("<Double-Button-1>", self._remove_cycle_client)
        self.cycle_clients.bind("<ButtonPress-1>", self._start_cycle_drag)
        self.cycle_clients.bind("<B1-Motion>", self._drag_cycle_client)
        ttk.Label(tab, text="可用客户端（双击加入当前循环组）").pack(anchor="w", pady=(5, 2))
        self.available_clients = tk.Listbox(tab, height=4)
        self.available_clients.pack(fill="both", expand=True)
        self.available_clients.bind("<Double-Button-1>", self._add_cycle_client)
        self._refresh_cycles()

    def _choose_color(self, active: bool) -> None:
        current = self.config.highlight_color if active else self.config.border_color
        color = colorchooser.askcolor(color=current if isinstance(current, str) else None, parent=self)[1]
        if color:
            if active:
                self.config.highlight_color = color
            else:
                self.config.border_color = color

    def _refresh_cycles(self) -> None:
        values = [group.description or f"循环组 {i + 1}" for i, group in enumerate(self.config.cycle_groups)]
        self.cycle_select["values"] = values
        if values and self.cycle_select.current() < 0:
            self.cycle_select.current(0)
            self._show_cycle()

    def _show_cycle(self) -> None:
        index = self.cycle_select.current()
        if not 0 <= index < len(self.config.cycle_groups):
            return
        group = self.config.cycle_groups[index]
        self.vars["cycle_description"].set(group.description)
        self.vars["cycle_forward"].set(", ".join(group.forward_hotkeys))
        self.vars["cycle_backward"].set(", ".join(group.backward_hotkeys))
        self.cycle_clients.delete(0, "end")
        clients = [value for _, value in sorted(group.clients_order.items())]
        if clients:
            self.cycle_clients.insert("end", *clients)

    def _save_cycle(self) -> None:
        index = self.cycle_select.current()
        if not 0 <= index < len(self.config.cycle_groups):
            return
        group = self.config.cycle_groups[index]
        group.description = str(self.vars["cycle_description"].get()).strip()
        group.forward_hotkeys = [x.strip() for x in str(self.vars["cycle_forward"].get()).split(",") if x.strip()]
        group.backward_hotkeys = [x.strip() for x in str(self.vars["cycle_backward"].get()).split(",") if x.strip()]
        group.clients_order = {i + 1: value for i, value in enumerate(self.cycle_clients.get(0, "end"))}

    def _add_cycle(self) -> None:
        self._save_cycle()
        self.config.cycle_groups.append(CycleGroup(f"循环组 {len(self.config.cycle_groups) + 1}"))
        self._refresh_cycles()
        self.cycle_select.current(len(self.config.cycle_groups) - 1)
        self._show_cycle()

    def _delete_cycle(self) -> None:
        index = self.cycle_select.current()
        if index >= 0:
            self.config.cycle_groups.pop(index)
        self.cycle_select.set("")
        self._refresh_cycles()

    def _add_cycle_client(self, event: tk.Event) -> str:
        index = self.available_clients.nearest(event.y)
        if self.cycle_select.current() >= 0 and 0 <= index < self.available_clients.size():
            title = self.available_clients.get(index)
            if title not in self.cycle_clients.get(0, "end"):
                self.cycle_clients.insert("end", title)
        return "break"

    def _remove_cycle_client(self, event: tk.Event) -> str:
        index = self.cycle_clients.nearest(event.y)
        if 0 <= index < self.cycle_clients.size():
            self.cycle_clients.delete(index)
        return "break"

    def _start_cycle_drag(self, event: tk.Event) -> None:
        self._cycle_drag_index = self.cycle_clients.nearest(event.y) if self.cycle_clients.size() else None

    def _drag_cycle_client(self, event: tk.Event) -> str:
        if self._cycle_drag_index is None or not self.cycle_clients.size():
            return "break"
        target = self.cycle_clients.nearest(event.y)
        if target != self._cycle_drag_index:
            items = list(self.cycle_clients.get(0, "end"))
            items.insert(target, items.pop(self._cycle_drag_index))
            self.cycle_clients.delete(0, "end")
            self.cycle_clients.insert("end", *items)
            self.cycle_clients.selection_set(target)
            self._cycle_drag_index = target
        return "break"

    def update_clients(self, titles: list[str]) -> None:
        if titles == self._client_titles:
            return
        self._client_titles = titles
        self.available_clients.delete(0, "end")
        if titles:
            self.available_clients.insert("end", *titles)
        self.status.configure(text=f"已发现 {len(titles)} 个 EVE 客户端" if titles else "正在等待 EVE 客户端…")

    def update_thumbnail_size(self, size: tuple[int, int]) -> None:
        self.vars["thumbnail_width"].set(size[0])
        self.vars["thumbnail_height"].set(size[1])

    def apply(self) -> bool:
        try:
            self._save_cycle()
            self.config.always_on_top = bool(self.vars["always_on_top"].get())
            self.config.show_overlays = bool(self.vars["show_overlays"].get())
            self.config.opacity = int(self.vars["opacity_percent"].get()) / 100
            self.config.thumbnail_size = (
                int(self.vars["thumbnail_width"].get()), int(self.vars["thumbnail_height"].get())
            )
            self.config.title_font["Size"] = float(self.vars["title_font_size"].get())
            self.config.highlight_thickness = int(self.vars["highlight_thickness"].get())
            self.config.apply_restrictions()
            self._apply_callback()
            self._refresh_cycles()
            return True
        except (ValueError, tk.TclError) as error:
            messagebox.showerror("设置无效", str(error), parent=self)
            return False
