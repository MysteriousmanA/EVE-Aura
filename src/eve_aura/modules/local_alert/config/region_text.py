import re
from tkinter import messagebox
from .region_cache import save_region_to_cache

# 支持负坐标：主屏幕左侧/上方的副屏在虚拟屏幕坐标系中坐标为负值
COORD_PATTERN = r"x1=(-?\d+),\s*y1=(-?\d+),\s*x2=(-?\d+),\s*y2=(-?\d+),\s*(\d+)x(\d+)"


def set_region_from_text(app, reverse=False):
    """从文本输入框解析区域坐标。reverse=True 时设置反预警区域。"""
    entry = app.reverse_region_text if reverse else app.region_text
    text = entry.get().strip()
    if not text:
        messagebox.showwarning("警告", "请输入区域坐标文本")
        return

    match = re.search(COORD_PATTERN, text)
    if not match:
        messagebox.showerror(
            "错误",
            "无法解析区域坐标\n请使用格式: (x1=123, y1=456, x2=789, y2=1011, 123x456)",
        )
        return

    try:
        x1 = int(match.group(1))
        y1 = int(match.group(2))
        x2 = int(match.group(3))
        y2 = int(match.group(4))
        width = int(match.group(5))
        height = int(match.group(6))
        if (x2 - x1 == width) and (y2 - y1 == height):
            target_name = "反预警" if reverse else "正向预警"
            if reverse:
                app.reverse_capture_region = (x1, y1, width, height)
            else:
                app.capture_region = (x1, y1, width, height)
            app.log_message(f"已从文本设置{target_name}区域: ({x1}, {y1}, {width}x{height})")
            save_region_to_cache(app, x1, y1, width, height, reverse=reverse)
        else:
            messagebox.showerror("错误", "坐标与尺寸不匹配")
    except ValueError:
        messagebox.showerror("错误", "坐标格式不正确")
