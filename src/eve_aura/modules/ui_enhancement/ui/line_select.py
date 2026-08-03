# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk

class LineSelectionWindow:
    """全屏线条选择窗口 - 仅水平/垂直"""
    
    def __init__(self, parent, line_width, line_color):
        self.parent = parent
        self.window = tk.Toplevel(parent)
        import tkinter.font as tkfont
        tkfont.nametofont("TkDefaultFont").configure(family="Microsoft YaHei", size=12)
        self.window.attributes('-fullscreen', True)
        self.window.attributes('-alpha', 0.3)
        self.window.configure(bg='black')
        self.window.title("绘制线条")
        
        self.line_width = line_width
        self.line_color = line_color
        
        self.start_x = None
        self.start_y = None
        self.selected_line = None
        self.line_id = None
        
        self.canvas = tk.Canvas(
            self.window,
            cursor='cross',
            highlightthickness=0,
            bg='black'
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        self.canvas.bind('<Button-1>', self.on_click)
        self.canvas.bind('<B1-Motion>', self.on_drag)
        self.canvas.bind('<ButtonRelease-1>', self.on_release)
        self.window.bind('<Escape>', lambda e: self.cancel())
        
        self.hint = None
        
    def on_click(self, event):
        self.start_x = event.x
        self.start_y = event.y
        if self.hint is not None:
            self.canvas.delete(self.hint)
        if self.line_id:
            self.canvas.delete(self.line_id)
            
    def on_drag(self, event):
        if self.start_x is not None and self.start_y is not None:
            if self.line_id:
                self.canvas.delete(self.line_id)
            
            dx = abs(event.x - self.start_x)
            dy = abs(event.y - self.start_y)
            
            if dx > dy:
                end_x = event.x
                end_y = self.start_y
            else:
                end_x = self.start_x
                end_y = event.y
            
            self.line_id = self.canvas.create_line(
                self.start_x, self.start_y,
                end_x, end_y,
                fill=self.line_color,
                width=self.line_width,
                capstyle=tk.ROUND
            )
            
    def on_release(self, event):
        if self.start_x is not None and self.start_y is not None:
            dx = abs(event.x - self.start_x)
            dy = abs(event.y - self.start_y)
            
            if dx > dy:
                line_type = 'horizontal'
                x1, y1 = self.start_x, self.start_y
                x2, y2 = event.x, self.start_y
            else:
                line_type = 'vertical'
                x1, y1 = self.start_x, self.start_y
                x2, y2 = self.start_x, event.y
            
            length = max(dx, dy)
            
            if length > 10:
                self.selected_line = {
                    'start': (x1, y1),
                    'end': (x2, y2),
                    'color': self.line_color,
                    'width': self.line_width,
                    'type': line_type,
                    'note': f'线条'
                }
                line_name = "水平" if line_type == 'horizontal' else "垂直"
                print(f"✅ {line_name}线已绘制：({x1},{y1}) → ({x2},{y2})")
            else:
                print("⚠️ 线条太短")
                
        self.window.destroy()
        
    def cancel(self):
        print("ℹ️ 线条绘制已取消")
        self.selected_line = None
        self.window.destroy()
        
    def run(self):
        self.window.wait_window()
        return self.selected_line
