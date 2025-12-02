# config_manager.py
import os
import re
import tkinter as tk
from tkinter import messagebox
from datetime import datetime
import cv2 # Add cv2 import here as it's needed for the save function

def load_region_from_cache(app):
    cache_path = os.path.join(app.current_directory, "ZoneCache.txt")
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding='utf-8') as f:
                lines = f.readlines()
                for line in lines:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    if line.startswith("区域坐标:"):
                        match = re.search(r'\((.*?)\)', line)
                        if match:
                            coord_text = match.group(1)
                            pattern = r"x1=(\d+),\s*y1=(\d+),\s*x2=(\d+),\s*y2=(\d+)[，,](\d+)x(\d+)"
                            match_coords = re.search(pattern, coord_text)
                            if match_coords:
                                x1 = int(match_coords.group(1))
                                y1 = int(match_coords.group(2))
                                x2 = int(match_coords.group(3))
                                y2 = int(match_coords.group(4))
                                width = int(match_coords.group(5))
                                height = int(match_coords.group(6))
                                if (x2 - x1 == width) and (y2 - y1 == height):
                                    app.capture_region = (x1, y1, width, height)
                                    if hasattr(app, 'region_text'):
                                        app.region_text.delete(0, tk.END)
                                        app.region_text.insert(0, coord_text)
                                    app.log_message(f"从缓存文件加载区域: ({x1}, {y1}, {width}x{height})")
                                    break
                    elif line.startswith("窗口大小:"):
                        try:
                            size_part = line.split(':')[1].strip()
                            w, h = map(int, size_part.split('x'))
                            app.root.geometry(f"{w}x{h}")
                            app.log_message(f"从缓存文件加载窗口大小: {w}x{h}")
                        except Exception as e:
                            app.log_message(f"加载窗口大小时出错: {e}")
        except Exception as e:
            app.log_message(f"加载区域缓存文件出错: {str(e)}")

def load_parameters_from_cache(app):
    cache_path = os.path.join(app.current_directory, "ParameterCache.txt")
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding='utf-8') as f:
                lines = f.readlines()
            for line in lines:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if line.startswith("检测间隔(秒):"):
                    try:
                        value = float(line.split(':')[1].strip())
                        if 0.1 <= value <= 2.0:
                            app.check_interval = value
                    except:
                        pass
                elif line.startswith("红色像素阈值:"):
                    try:
                        value = int(line.split(':')[1].strip())
                        if 1 <= value <= 50:
                            app.red_pixel_threshold = value
                    except:
                        pass
                elif line.startswith("白色像素阈值:"):
                    try:
                        value = int(line.split(':')[1].strip())
                        if 0 <= value <= 50:
                            app.white_pixel_threshold = value
                    except:
                        pass
                elif line.startswith("任务栏待机:"):
                    try:
                        value = line.split(':')[1].strip().lower()
                        if value in ['true', '1', 'yes', 'on']:
                            app.minimize_to_tray_enabled.set(True)
                        else:
                            app.minimize_to_tray_enabled.set(False)
                    except:
                        pass
                elif line.startswith("后台结束工作提示:"):
                    try:
                        value = line.split(':')[1].strip().lower()
                        if value in ['true', '1', 'yes', 'on']:
                            app.background_exit_notification_enabled.set(True)
                        else:
                            app.background_exit_notification_enabled.set(False)
                    except:
                        pass
                elif line.startswith("是否显示日志:"):
                    try:
                        value = line.split(':')[1].strip().lower()
                        if value in ['true', '1', 'yes', 'on']:
                            app.show_log_enabled.set(True)
                        else:
                            app.show_log_enabled.set(False)
                    except:
                        pass
                elif line.startswith("暂停预警时长(秒):"):
                    try:
                        value = int(line.split(':')[1].strip())
                        if 60 <= value <= 300:
                            app.pause_duration_var.set(value)
                    except:
                        pass
            app.interval_var.set(app.check_interval)
            app.red_threshold_var.set(app.red_pixel_threshold)
            app.white_threshold_var.set(app.white_pixel_threshold)
            app.interval_label.configure(text=f"{app.check_interval:.1f}")
            app.red_threshold_label.configure(text=f"{app.red_pixel_threshold}")
            app.white_threshold_label.configure(text=f"{app.white_pixel_threshold}")
            app.interval_entry.delete(0, tk.END)
            app.interval_entry.insert(0, f"{app.check_interval:.1f}")
            app.red_threshold_entry.delete(0, tk.END)
            app.red_threshold_entry.insert(0, f"{app.red_pixel_threshold}")
            app.white_threshold_entry.delete(0, tk.END)
            app.white_threshold_entry.insert(0, f"{app.white_pixel_threshold}")
            app.tray_checkbox.state(['!alternate'])
            app.tray_checkbox.state(['selected' if app.minimize_to_tray_enabled.get() else '!selected'])
            app.notification_checkbox.state(['!alternate'])
            app.notification_checkbox.state(['selected' if app.background_exit_notification_enabled.get() else '!selected'])
            app.show_log_checkbox.state(['!alternate'])
            app.show_log_checkbox.state(['selected' if app.show_log_enabled.get() else '!selected'])
            app.update_pause_duration_label(app.pause_duration_var.get())
            app.log_message("从缓存文件加载参数设置成功")
        except Exception as e:
            app.log_message(f"加载参数缓存文件出错: {str(e)}")

def save_region_to_cache(app, x, y, w, h):
    cache_path = os.path.join(app.current_directory, "ZoneCache.txt")
    try:
        root_width = app.root.winfo_width()
        root_height = app.root.winfo_height()
        if root_width <= 1 or root_height <= 1:
            geom = app.root.geometry()
            try:
                parts = geom.split('x')
                root_width = int(parts[0])
                root_height = int(parts[1].split('+')[0])
            except:
                root_width, root_height = 500, 800
        with open(cache_path, "w", encoding='utf-8') as f:
            f.write("# ZoneCache.txt - 区域坐标和窗口大小缓存文件\n")
            f.write("# 请勿手动修改此文件\n")
            f.write(f"区域坐标: (x1={x}, y1={y}, x2={x+w}, y2={y+h}，{w}x{h})\n")
            f.write(f"窗口大小: {root_width}x{root_height}\n")
        app.log_message(f"区域和窗口大小已保存到缓存文件: {cache_path}")
    except Exception as e:
        app.log_message(f"保存区域和窗口大小到缓存文件时出错: {str(e)}")

def save_window_size_to_cache(app):
    cache_path = os.path.join(app.current_directory, "ZoneCache.txt")
    try:
        root_width = app.root.winfo_width()
        root_height = app.root.winfo_height()
        if root_width <= 1 or root_height <= 1:
            geom = app.root.geometry()
            try:
                parts = geom.split('x')
                root_width = int(parts[0])
                root_height = int(parts[1].split('+')[0])
            except:
                root_width, root_height = 500, 800
        existing_lines = []
        region_line = ""
        if os.path.exists(cache_path):
            with open(cache_path, "r", encoding='utf-8') as f:
                existing_lines = f.readlines()
            for line in existing_lines:
                if line.startswith("区域坐标:"):
                    region_line = line.strip()
                    break
        with open(cache_path, "w", encoding='utf-8') as f:
            f.write("# ZoneCache.txt - 区域坐标和窗口大小缓存文件\n")
            f.write("# 请勿手动修改此文件\n")
            if region_line:
                f.write(f"{region_line}\n")
            else:
                f.write("# 区域坐标: (尚未设置)\n")
            f.write(f"窗口大小: {root_width}x{root_height}\n")
        app.log_message(f"窗口大小已保存到缓存文件: {root_width}x{root_height}")
    except Exception as e:
        app.log_message(f"保存窗口大小到缓存文件时出错: {str(e)}")

def save_parameters_to_cache(app):
    cache_path = os.path.join(app.current_directory, "ParameterCache.txt")
    try:
        existing_lines = []
        if os.path.exists(cache_path):
            with open(cache_path, "r", encoding='utf-8') as f:
                existing_lines = f.readlines()
        new_content = []
        new_content.append("# ParameterCache.txt - 参数设置缓存文件\n")
        new_content.append("# 请勿手动修改此文件\n")
        new_content.append(f"检测间隔(秒): {app.interval_var.get():.1f}\n")
        new_content.append(f"红色像素阈值: {app.red_threshold_var.get()}\n")
        new_content.append(f"白色像素阈值: {app.white_threshold_var.get()}\n")
        new_content.append(f"任务栏待机: {app.minimize_to_tray_enabled.get()}\n")
        new_content.append(f"后台结束工作提示: {app.background_exit_notification_enabled.get()}\n")
        new_content.append(f"是否显示日志: {app.show_log_enabled.get()}\n")
        new_content.append(f"暂停预警时长(秒): {app.pause_duration_var.get()}\n")

        with open(cache_path, "w", encoding='utf-8') as f:
            f.writelines(new_content)
    except Exception as e:
        app.log_message(f"保存参数设置到缓存文件时出错: {str(e)}")

def update_parameter_from_entry(app, param_type):
    try:
        if param_type == 'interval':
            value = float(app.interval_entry.get())
            if 0.1 <= value <= 2.0:
                app.interval_var.set(value)
                app.check_interval = value
                app.interval_label.configure(text=f"{value:.1f}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "检测间隔必须在0.1到2.0之间！")
        elif param_type == 'red':
            value = int(app.red_threshold_entry.get())
            if 1 <= value <= 50:
                app.red_threshold_var.set(value)
                app.red_pixel_threshold = value
                app.red_threshold_label.configure(text=f"{value}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "红色像素阈值必须在1到50之间！")
        elif param_type == 'white':
            value = int(app.white_threshold_entry.get())
            if 0 <= value <= 50:
                app.white_threshold_var.set(value)
                app.white_pixel_threshold = value
                app.white_threshold_label.configure(text=f"{value}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "白色像素阈值必须在0到50之间！")
    except ValueError:
        messagebox.showerror("错误", "请输入有效的整数！")

def update_interval_label(app, value):
    value = float(value)
    app.interval_label.configure(text=f"{value:.1f}")
    app.interval_entry.delete(0, tk.END)
    app.interval_entry.insert(0, f"{value:.1f}")

def update_red_threshold_label(app, value):
    value = int(float(value))
    app.red_threshold_label.configure(text=f"{value}")
    app.red_threshold_entry.delete(0, tk.END)
    app.red_threshold_entry.insert(0, f"{value}")

def update_white_threshold_label(app, value):
    value = int(float(value))
    app.white_threshold_label.configure(text=f"{value}")
    app.white_threshold_entry.delete(0, tk.END)
    app.white_threshold_entry.insert(0, f"{value}")

def update_pause_duration_label(app, value):
    total_seconds = int(float(value))
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    app.pause_duration_label.configure(text=f"{minutes}:{seconds:02d}")

def set_region_from_text(app):
    text = app.region_text.get().strip()
    if not text:
        messagebox.showwarning("警告", "请输入区域坐标文本！")
        return
    pattern = r"x1=(\d+),\s*y1=(\d+),\s*x2=(\d+),\s*y2=(\d+)[，,](\d+)x(\d+)"
    match = re.search(pattern, text)
    if match:
        try:
            x1 = int(match.group(1))
            y1 = int(match.group(2))
            x2 = int(match.group(3))
            y2 = int(match.group(4))
            width = int(match.group(5))
            height = int(match.group(6))
            if (x2 - x1 == width) and (y2 - y1 == height):
                app.capture_region = (x1, y1, width, height)
                app.log_message(f"从文本设置区域成功: ({x1}, {y1}, {width}x{height})")
                save_region_to_cache(app, x1, y1, width, height)
            else:
                messagebox.showerror("错误", "坐标与尺寸不匹配！")
        except ValueError:
            messagebox.showerror("错误", "坐标格式不正确！")
    else:
        messagebox.showerror("错误", "无法解析区域坐标！\n请使用格式: (x1=123, y1=456, x2=789, y2=1011，123x456)")


# --- 新增：以下两个函数从原始的 GameAlertSystem 类移动到这里 ---
def load_background_templates_from_files(app):
    """在启动时从文件加载3个背景模板"""
    for i in range(3):
        file_path = os.path.join(app.current_directory, f"reference{i+1}.png")
        if os.path.exists(file_path):
            try:
                # 使用OpenCV读取图像
                img = cv2.imread(file_path)
                if img is not None:
                    app.background_templates[i] = img
                    app.log_message(f"✅ 从文件加载参照背景 {i+1} 成功")
                else:
                    app.log_message(f"❌ 参照背景 {i+1} 文件存在但读取失败")
            except Exception as e:
                app.log_message(f"❌ 加载参照背景 {i+1} 时出错: {e}")
        else:
            app.log_message(f"ℹ️  参照背景 {i+1} 文件 (reference{i+1}.png) 不存在")
    # 加载完成后，更新所有背景显示
    for i in range(3):
        app.root.after(0, app.update_background_display, i)

def save_background_template_to_file(app, index):
    """将指定索引的背景模板保存到文件"""
    if app.background_templates[index] is not None:
        file_path = os.path.join(app.current_directory, f"reference{index+1}.png")
        try:
            # 使用OpenCV保存图像
            success = cv2.imwrite(file_path, app.background_templates[index])
            if success:
                app.log_message(f"✅ 参照背景 {index+1} 已保存至 {file_path}")
            else:
                app.log_message(f"❌ 保存参照背景 {index+1} 失败")
        except Exception as e:
            app.log_message(f"❌ 保存参照背景 {index+1} 时出错: {e}")

# --- 新增结束 ---
