# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

from eve_aura.utils.safe import safe_call
from eve_aura.services.config_manager import ConfigManager, default_cache_dir
from eve_aura.ui.collapsible import CollapsibleSection
from ..services import history, overlays, table_ops, line_actions

class UIEnhancementView:
    """屏幕画线工具 - 表格列表管理"""
    
    def __init__(self, parent, root, screen_capture=None, config_manager=None):
        self.window_root = root
        self.root = ttk.Frame(parent, padding=12)
        if screen_capture is None:
            from eve_aura.services.screen_capture import ScreenCapture
            screen_capture = ScreenCapture()
        self.screen_capture = screen_capture
        self.config_manager = config_manager or ConfigManager(default_cache_dir())
        self._closed = False
        self.apply_theme()
        
        # 线条数据存储
        self.lines = []
        self.selected_line_index = None
        
        # 覆盖层窗口引用
        self.overlay_windows = []
        
        # 默认线条设置
        self.line_color = "#0088ff"  # 蓝色
        self.line_width = 2
        self.selected_color = "#ff0000"  # 选中时红色
        
        # 显示开关
        self.is_showing = True
        
        # 防止并发刷新
        self.refresh_lock = False
        
        # 操作历史（用于撤销）
        self.operation_history = []
        self.max_history = 20
        
        self.setup_ui()
        self.load_lines_from_cache()
        
    def apply_theme(self):
        """窗口美化：统一字体、颜色与控件风格"""
        bg = "#f5f7fb"
        card = "#ffffff"
        border = "#d9dde7"
        accent = "#4f8cff"
        text_color = "#1f2933"

        self.window_root.configure(bg=bg)
        self.window_root.option_add("*Font", ("Microsoft YaHei", 9))
        style = ttk.Style(self.window_root)
        safe_call(style.theme_use, "clam")

        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=text_color, font=("Microsoft YaHei", 9))
        style.configure("TLabelFrame", background=bg, foreground=text_color, bordercolor=border)
        style.configure("TLabelFrame.Label", background=bg, foreground=text_color, font=("Microsoft YaHei", 9, "bold"))
        style.configure("TButton", font=("Microsoft YaHei", 9), padding=(8, 4))
        style.configure("Primary.TButton", background=accent, foreground="white")
        style.map("Primary.TButton", background=[("active", "#3e79e6")])
        style.configure("Treeview", background=card, fieldbackground=card, foreground=text_color, bordercolor=border, font=("Microsoft YaHei", 9), rowheight=22)
        style.configure("Treeview.Heading", font=("Microsoft YaHei", 9, "bold"))

    def setup_ui(self):
        """创建控制界面"""
        # === 标题 ===
        ttk.Label(
            self.root,
            text="📏 屏幕画线工具",
            font=("Arial", 16, "bold")
        ).pack(pady=10)
        
        # === 线条设置 ===
        settings_frame = CollapsibleSection(self.root, "🎨 线条设置", config_manager=self.config_manager, namespace="ui_enhancement")
        settings_frame.pack(fill=tk.X, padx=10, pady=(5, 0))
        
        # 第一行：粗细和颜色
        row1 = ttk.Frame(settings_frame.body)
        row1.pack(fill=tk.X, pady=3)
        
        ttk.Label(row1, text="粗细:", width=6).pack(side=tk.LEFT)
        self.width_var = tk.IntVar(value=2)
        width_scale = ttk.Scale(
            row1,
            from_=1,
            to=20,
            variable=self.width_var,
            orient=tk.HORIZONTAL,
            length=150,
            command=lambda v: self.width_label.config(text=f"{int(float(v))}px")
        )
        width_scale.pack(side=tk.LEFT, padx=5)
        self.width_label = ttk.Label(row1, text="2px", width=5)
        self.width_label.pack(side=tk.LEFT)
        
        ttk.Label(row1, text="颜色:", width=6).pack(side=tk.LEFT, padx=(15, 0))
        self.color_btn = tk.Button(
            row1,
            bg=self.line_color,
            width=6,
            command=self.choose_color
        )
        self.color_btn.pack(side=tk.LEFT, padx=5)
        self.color_label = ttk.Label(row1, text=self.line_color, width=10)
        self.color_label.pack(side=tk.LEFT)

        ttk.Label(row1, text="选中色:", width=6).pack(side=tk.LEFT, padx=(15, 0))
        self.selected_color_btn = tk.Button(
            row1,
            bg=self.selected_color,
            width=6,
            command=self.choose_selected_color
        )
        self.selected_color_btn.pack(side=tk.LEFT, padx=5)
        self.selected_color_label = ttk.Label(row1, text=self.selected_color, width=10)
        self.selected_color_label.pack(side=tk.LEFT)
        
        # === 控制按钮 ===
        control_frame = CollapsibleSection(self.root, "⚙️ 控制", config_manager=self.config_manager, namespace="ui_enhancement")
        control_frame.pack(fill=tk.X, padx=10)
        
        btn_row1 = ttk.Frame(control_frame.body)
        btn_row1.pack(fill=tk.X, pady=3)
        
        ttk.Button(
            btn_row1,
            text="➕ 添加新线条",
            command=self.add_new_line,
            width=12
        ).pack(side=tk.LEFT, padx=3)
        
        ttk.Button(
            btn_row1,
            text="👁️ 隐藏/显示",
            command=self.toggle_visibility,
            width=12
        ).pack(side=tk.LEFT, padx=3)
        
        ttk.Button(
            btn_row1,
            text="💾 保存",
            command=self.save_lines_to_cache,
            width=12
        ).pack(side=tk.LEFT, padx=3)
        
        ttk.Button(
            btn_row1,
            text="🗑️ 清除全部",
            command=self.clear_all_lines,
            width=12
        ).pack(side=tk.LEFT, padx=3)
        
        # === 线条列表（表格形式）===
        list_frame = CollapsibleSection(self.root, "📋 线条列表 (点击选中)", config_manager=self.config_manager, namespace="ui_enhancement")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 5))
        
        # 列表工具栏
        list_toolbar = ttk.Frame(list_frame.body)
        list_toolbar.pack(fill=tk.X, pady=3)

        ttk.Button(
            list_toolbar,
            text="⛔ 取消选中",
            command=self.clear_selection,
            width=15
        ).pack(side=tk.LEFT, padx=2)

        ttk.Button(
            list_toolbar,
            text="✏️ 修改线条",
            command=self.modify_line,
            width=15
        ).pack(side=tk.LEFT, padx=2)

        ttk.Button(
            list_toolbar,
            text="🗑️ 删除线条",
            command=self.delete_selected_line,
            width=15
        ).pack(side=tk.LEFT, padx=2)

        ttk.Button(
            list_toolbar,
            text="↩️ 撤销改动",
            command=self.undo_last_operation,
            width=15
        ).pack(side=tk.LEFT, padx=2)

        # === 表格（Treeview）===
        table_frame = ttk.Frame(list_frame.body)
        table_frame.pack(fill=tk.BOTH, expand=True)
        
        columns = ("序号", "类型", "粗细", "颜色", "备注", "坐标")
        self.line_table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=10,
            selectmode="browse"
        )
        
        self.line_table.heading("序号", text="序号")
        self.line_table.heading("类型", text="类型")
        self.line_table.heading("粗细", text="粗细")
        self.line_table.heading("颜色", text="颜色")
        self.line_table.heading("备注", text="备注")
        self.line_table.heading("坐标", text="坐标")
        
        self.line_table.column("序号", width=50, anchor="center")
        self.line_table.column("类型", width=60, anchor="center")
        self.line_table.column("粗细", width=50, anchor="center")
        self.line_table.column("颜色", width=80, anchor="center")
        self.line_table.column("备注", width=120, anchor="w")
        self.line_table.column("坐标", width=150, anchor="w")
        
        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.line_table.yview)
        self.line_table.configure(yscrollcommand=scrollbar.set)
        
        self.line_table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Drag highlight style
        self.line_table.tag_configure("drop_target", background="#e6f2ff")
        
        self.line_table.bind('<<TreeviewSelect>>', self.on_table_select)
        self.line_table.bind("<ButtonPress-1>", self._on_drag_start)
        self.line_table.bind("<B1-Motion>", self._on_drag_motion)
        self.line_table.bind("<ButtonRelease-1>", self._on_drag_drop)
        self.line_table.bind('<Double-1>', self.on_table_double_click)
        
        # === 状态栏 ===
        self.status_label = ttk.Label(
            self.root,
            text="就绪",
            foreground="gray"
        )
        self.status_label.pack(pady=5)
        
        self.update_lines_table()
        
    def save_operation_history(self, operation_type, description):
        return history.save_operation_history(self, operation_type, description)

    def add_new_line(self):
        return line_actions.add_new_line(self)

    def show_line_on_screen(self, line_data, index):
        return overlays.show_line_on_screen(self, line_data, index)

    def refresh_all_overlays(self):
        return overlays.refresh_all_overlays(self)

    def toggle_visibility(self):
        return overlays.toggle_visibility(self)

    def clear_all_lines(self):
        return line_actions.clear_all_lines(self)

    def update_lines_table(self):
        return table_ops.update_lines_table(self)

    def _on_drag_start(self, event):
        return table_ops.on_drag_start(self, event)

    def _on_drag_motion(self, event):
        return table_ops.on_drag_motion(self, event)

    def _on_drag_drop(self, event):
        return table_ops.on_drag_drop(self, event)

    def on_table_select(self, event):
        return table_ops.on_table_select(self, event)

    def clear_selection(self):
        return table_ops.clear_selection(self)

    def on_table_double_click(self, event):
        return table_ops.on_table_double_click(self, event)

    def select_line(self, index):
        return table_ops.select_line(self, index)

    def _delayed_refresh(self):
        return table_ops.delayed_refresh(self)

    def edit_line_note(self, index=None):
        return line_actions.edit_line_note(self, index)

    def modify_line(self):
        return line_actions.modify_line(self)

    def edit_line_width(self, index):
        return line_actions.edit_line_width(self, index)

    def edit_line_color(self, index):
        return line_actions.edit_line_color(self, index)

    def delete_selected_line(self):
        return line_actions.delete_selected_line(self)

    def undo_last_operation(self):
        return history.undo_last_operation(self)

    def choose_color(self):
        return line_actions.choose_color(self)

    def choose_selected_color(self):
        return line_actions.choose_selected_color(self)

    def save_lines_to_cache(self):
        """保存线条数据到缓存文件"""
        try:
            cache_data = {
                'lines': self.lines,
                'default_color': self.line_color,
                'default_width': self.width_var.get(),
                'selected_color': self.selected_color,
            }
            if not self.config_manager.save("ui_enhancement", cache_data):
                raise OSError("配置文件写入失败")
            return True
        except Exception as e:
            messagebox.showerror("保存错误", f"缓存保存失败: {e}")
            return False

    def load_lines_from_cache(self):
        """从缓存文件加载线条数据"""
        try:
            cache_data = self.config_manager.load_with_legacy_json(
                "ui_enhancement",
                "ui_enhancement_cache.json",
            )
            if not cache_data:
                return
            self.lines = cache_data.get('lines', [])

            if 'default_color' in cache_data:
                self.line_color = cache_data['default_color']
                self.color_btn.config(bg=self.line_color)
                self.color_label.config(text=self.line_color)

            if 'default_width' in cache_data:
                self.width_var.set(cache_data['default_width'])
                self.width_label.config(text=f"{cache_data['default_width']}px")

            if 'selected_color' in cache_data:
                self.selected_color = cache_data['selected_color']
                self.selected_color_btn.config(bg=self.selected_color)
                self.selected_color_label.config(text=self.selected_color)

            for i, line_data in enumerate(self.lines):
                self.show_line_on_screen(line_data, i)

            self.update_lines_table()
            self.status_label.config(
                text=f"已加载 {len(self.lines)} 条线条",
                foreground="green",
            )
        except Exception as e:
            print(f"缓存加载失败: {e}")

    def run(self):
        """启动窗口主循环"""
        self.window_root.mainloop()

    def shutdown(self) -> None:
        """Destroy owned overlay windows without closing shared services."""
        if self._closed:
            return
        self._closed = True
        for overlay in self.overlay_windows[:]:
            safe_call(overlay.destroy)
        self.overlay_windows.clear()
