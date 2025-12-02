# config_manager.py
import os
import re
import tkinter as tk
from tkinter import messagebox
from datetime import datetime
import cv2

# ============================================
# 区域缓存管理
# ============================================

# ----------------------------
# 从缓存加载区域设置
# ----------------------------

def load_region_from_cache(app):
    cache_path = os.path.join(app.current_directory, "ZoneCache.txt")
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding='utf-8') as f:
                lines = f.readlines()
                
            region_loaded = False
            fullscreen_region_loaded = False
            window_size_loaded = False
            
            for line in lines:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                    
                # 加载红色像素检测区域
                if line.startswith("区域坐标:") and not region_loaded:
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
                                region_loaded = True
                                
                # 加载全屏覆盖区域
                elif line.startswith("全屏覆盖区域:") and not fullscreen_region_loaded:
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
                                app.fullscreen_cover_region = (x1, y1, width, height)
                                if hasattr(app, 'fullscreen_region_text'):
                                    app.fullscreen_region_text.delete(0, tk.END)
                                    app.fullscreen_region_text.insert(0, coord_text)
                                app.log_message(f"从缓存文件加载全屏覆盖区域: ({x1}, {y1}, {width}x{height})")
                                fullscreen_region_loaded = True
                                
                # 加载窗口大小
                elif line.startswith("窗口大小:") and not window_size_loaded:
                    try:
                        size_part = line.split(':')[1].strip()
                        w, h = map(int, size_part.split('x'))
                        app.root.geometry(f"{w}x{h}")
                        app.log_message(f"从缓存文件加载窗口大小: {w}x{h}")
                        window_size_loaded = True
                    except Exception as e:
                        app.log_message(f"加载窗口大小时出错: {e}")
                        
        except Exception as e:
            app.log_message(f"加载区域缓存文件出错: {str(e)}")

# ----------------------------
# 保存区域到缓存
# ----------------------------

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
        
        # 读取现有文件内容，保留全屏覆盖区域设置
        existing_lines = []
        fullscreen_region_line = ""
        if os.path.exists(cache_path):
            with open(cache_path, "r", encoding='utf-8') as f:
                existing_lines = f.readlines()
            for line in existing_lines:
                if line.startswith("全屏覆盖区域:"):
                    fullscreen_region_line = line.strip()
        
        with open(cache_path, "w", encoding='utf-8') as f:
            f.write("# ZoneCache.txt - 区域坐标和窗口大小缓存文件\n")
            f.write("# 请勿手动修改此文件\n")
            f.write(f"区域坐标: (x1={x}, y1={y}, x2={x+w}, y2={y+h}，{w}x{h})\n")
            if fullscreen_region_line:
                f.write(f"{fullscreen_region_line}\n")
            else:
                f.write("# 全屏覆盖区域: (尚未设置)\n")
            f.write(f"窗口大小: {root_width}x{root_height}\n")
        app.log_message(f"区域和窗口大小已保存到缓存文件: {cache_path}")
    except Exception as e:
        app.log_message(f"保存区域和窗口大小到缓存文件时出错: {str(e)}")

def save_fullscreen_region_to_cache(app, x, y, w, h):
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
        
        # 读取现有文件内容，保留红色检测区域设置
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
            f.write(f"全屏覆盖区域: (x1={x}, y1={y}, x2={x+w}, y2={y+h}，{w}x{h})\n")
            f.write(f"窗口大小: {root_width}x{root_height}\n")
        app.log_message(f"全屏覆盖区域和窗口大小已保存到缓存文件: {cache_path}")
    except Exception as e:
        app.log_message(f"保存全屏覆盖区域和窗口大小到缓存文件时出错: {str(e)}")

# === 新增：保存全屏覆盖区域到缓存 ===
def save_fullscreen_region_to_cache(app, x, y, w, h):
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
        
        # 读取现有文件内容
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
            f.write(f"全屏覆盖区域: (x1={x}, y1={y}, x2={x+w}, y2={y+h}，{w}x{h})\n")
            f.write(f"窗口大小: {root_width}x{root_height}\n")
        app.log_message(f"全屏覆盖区域和窗口大小已保存到缓存文件: {cache_path}")
    except Exception as e:
        app.log_message(f"保存全屏覆盖区域和窗口大小到缓存文件时出错: {str(e)}")

# ----------------------------
# 保存窗口大小到缓存
# ----------------------------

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
        fullscreen_region_line = ""
        if os.path.exists(cache_path):
            with open(cache_path, "r", encoding='utf-8') as f:
                existing_lines = f.readlines()
            for line in existing_lines:
                if line.startswith("区域坐标:"):
                    region_line = line.strip()
                elif line.startswith("全屏覆盖区域:"):
                    fullscreen_region_line = line.strip()
        with open(cache_path, "w", encoding='utf-8') as f:
            f.write("# ZoneCache.txt - 区域坐标和窗口大小缓存文件\n")
            f.write("# 请勿手动修改此文件\n")
            if region_line:
                f.write(f"{region_line}\n")
            else:
                f.write("# 区域坐标: (尚未设置)\n")
            if fullscreen_region_line:
                f.write(f"{fullscreen_region_line}\n")
            else:
                f.write("# 全屏覆盖区域: (尚未设置)\n")
            f.write(f"窗口大小: {root_width}x{root_height}\n")
        app.log_message(f"窗口大小已保存到缓存文件: {root_width}x{root_height}")
    except Exception as e:
        app.log_message(f"保存窗口大小到缓存文件时出错: {str(e)}")

# ============================================
# 参数缓存管理
# ============================================

# ----------------------------
# 从缓存加载参数设置
# ----------------------------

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
                        if 1 <= value <= 1000:
                            app.red_pixel_threshold = value
                    except:
                        pass
                # === 新增：加载背景相似度阈值 ===
                elif line.startswith("背景相似度阈值:"):
                    try:
                        value = float(line.split(':')[1].strip())
                        if 0.5 <= value <= 1.0:  # 合理范围限制
                            app.background_similarity_threshold = value
                    except:
                        pass
                # === 新增：加载白色像素阈值 ===
                elif line.startswith("白色像素阈值:"):
                    try:
                        value = int(line.split(':')[1].strip())
                        if 1 <= value <= 10000:
                            app.white_pixel_threshold = value
                    except:
                        pass
                # === 新增：加载防全屏覆盖开关 ===
                elif line.startswith("防全屏覆盖:"):
                    try:
                        value = line.split(':')[1].strip().lower()
                        if value in ['true', '1', 'yes', 'on']:
                            app.anti_fullscreen_enabled = True
                        else:
                            app.anti_fullscreen_enabled = False
                    except:
                        pass
                # === 新增：加载预警时弹出窗口开关 ===
                elif line.startswith("预警时弹出窗口:"):
                    try:
                        value = line.split(':')[1].strip().lower()
                        if value in ['true', '1', 'yes', 'on']:
                            app.alert_popup_window_enabled = True
                        else:
                            app.alert_popup_window_enabled = False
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
                elif line.startswith("预警时显示区域框:"):
                    try:
                        value = line.split(':')[1].strip().lower()
                        if value in ['true', '1', 'yes', 'on']:
                            app.show_region_overlay_var.set(True)
                        else:
                            app.show_region_overlay_var.set(False)
                    except:
                        pass
            
            # 更新UI控件
            app.interval_var.set(app.check_interval)
            app.red_threshold_var.set(app.red_pixel_threshold)
            # === 新增：设置相似度阈值变量 ===
            if hasattr(app, 'similarity_threshold_var'):
                app.similarity_threshold_var.set(app.background_similarity_threshold)
            # === 新增：设置白色像素阈值变量 ===
            if hasattr(app, 'white_threshold_var'):
                app.white_threshold_var.set(app.white_pixel_threshold)
            # === 新增：设置防全屏覆盖开关变量 ===
            if hasattr(app, 'anti_fullscreen_var'):
                app.anti_fullscreen_var.set(app.anti_fullscreen_enabled)
            # === 新增：设置预警时弹出窗口变量 ===
            if hasattr(app, 'alert_popup_window_var'):
                app.alert_popup_window_var.set(app.alert_popup_window_enabled)
            
            app.interval_label.configure(text=f"{app.check_interval:.1f}")
            app.red_threshold_label.configure(text=f"{app.red_pixel_threshold}")
            app.interval_entry.delete(0, tk.END)
            app.interval_entry.insert(0, f"{app.check_interval:.1f}")
            app.red_threshold_entry.delete(0, tk.END)
            app.red_threshold_entry.insert(0, f"{app.red_pixel_threshold}")
            
            # === 新增：更新相似度阈值输入框 ===
            if hasattr(app, 'similarity_threshold_entry') and app.similarity_threshold_entry:
                app.similarity_threshold_entry.delete(0, tk.END)
                app.similarity_threshold_entry.insert(0, f"{app.background_similarity_threshold:.2f}")
            
            # === 新增：更新白色像素阈值输入框 ===
            if hasattr(app, 'white_threshold_entry') and app.white_threshold_entry:
                app.white_threshold_entry.delete(0, tk.END)
                app.white_threshold_entry.insert(0, f"{app.white_pixel_threshold}")
            
            app.tray_checkbox.state(['!alternate'])
            app.tray_checkbox.state(['selected' if app.minimize_to_tray_enabled.get() else '!selected'])
            app.notification_checkbox.state(['!alternate'])
            app.notification_checkbox.state(['selected' if app.background_exit_notification_enabled.get() else '!selected'])
            app.show_log_checkbox.state(['!alternate'])
            app.show_log_checkbox.state(['selected' if app.show_log_enabled.get() else '!selected'])
            app.show_region_overlay_checkbox.state(['!alternate'])
            app.show_region_overlay_checkbox.state(['selected' if app.show_region_overlay_var.get() else '!selected'])
            # === 新增：更新防全屏覆盖复选框状态 ===
            if hasattr(app, 'anti_fullscreen_checkbox'):
                app.anti_fullscreen_checkbox.state(['!alternate'])
                app.anti_fullscreen_checkbox.state(['selected' if app.anti_fullscreen_enabled else '!selected'])
            # === 新增：更新预警时弹出窗口复选框状态 ===
            if hasattr(app, 'alert_popup_checkbox'):
                app.alert_popup_checkbox.state(['!alternate'])
                app.alert_popup_checkbox.state(['selected' if app.alert_popup_window_enabled else '!selected'])
            
            app.update_pause_duration_label(app.pause_duration_var.get())
            app.log_message("从缓存文件加载参数设置成功")
        except Exception as e:
            app.log_message(f"加载参数缓存文件出错: {str(e)}")

# ----------------------------
# 保存参数到缓存
# ----------------------------

def save_parameters_to_cache(app):
    cache_path = os.path.join(app.current_directory, "ParameterCache.txt")
    try:
        new_content = []
        new_content.append("# ParameterCache.txt - 参数设置缓存文件\n")
        new_content.append("# 请勿手动修改此文件\n")
        new_content.append(f"检测间隔(秒): {app.interval_var.get():.1f}\n")
        new_content.append(f"红色像素阈值: {app.red_threshold_var.get()}\n")
        # === 新增：保存背景相似度阈值 ===
        if hasattr(app, 'similarity_threshold_var'):
            new_content.append(f"背景相似度阈值: {app.similarity_threshold_var.get():.2f}\n")
        else:
            new_content.append(f"背景相似度阈值: {app.background_similarity_threshold:.2f}\n")
        # === 新增：保存白色像素阈值 ===
        if hasattr(app, 'white_threshold_var'):
            new_content.append(f"白色像素阈值: {app.white_threshold_var.get()}\n")
        else:
            new_content.append(f"白色像素阈值: {app.white_pixel_threshold}\n")
        # === 新增：保存防全屏覆盖开关 ===
        if hasattr(app, 'anti_fullscreen_var'):
            new_content.append(f"防全屏覆盖: {app.anti_fullscreen_var.get()}\n")
        else:
            new_content.append(f"防全屏覆盖: {app.anti_fullscreen_enabled}\n")
        # === 新增：保存预警时弹出窗口开关 ===
        if hasattr(app, 'alert_popup_window_var'):
            new_content.append(f"预警时弹出窗口: {app.alert_popup_window_var.get()}\n")
        else:
            new_content.append(f"预警时弹出窗口: {app.alert_popup_window_enabled}\n")
        new_content.append(f"任务栏待机: {app.minimize_to_tray_enabled.get()}\n")
        new_content.append(f"后台结束工作提示: {app.background_exit_notification_enabled.get()}\n")
        new_content.append(f"是否显示日志: {app.show_log_enabled.get()}\n")
        new_content.append(f"暂停预警时长(秒): {app.pause_duration_var.get()}\n")
        new_content.append(f"预警时显示区域框: {app.show_region_overlay_var.get()}\n")
        with open(cache_path, "w", encoding='utf-8') as f:
            f.writelines(new_content)
    except Exception as e:
        app.log_message(f"保存参数设置到缓存文件时出错: {str(e)}")

# ============================================
# 参数更新函数
# ============================================

# ----------------------------
# 从输入框更新参数
# ----------------------------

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
            if 1 <= value <= 1000:
                app.red_threshold_var.set(value)
                app.red_pixel_threshold = value
                app.red_threshold_label.configure(text=f"{value}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "红色像素阈值必须在1到1000之间！")
        # === 新增：相似度阈值更新 ===
        elif param_type == 'similarity':
            value = float(app.similarity_threshold_entry.get())
            if 0.5 <= value <= 1.0:  # 合理范围限制
                if hasattr(app, 'similarity_threshold_var'):
                    app.similarity_threshold_var.set(value)
                app.background_similarity_threshold = value
                if hasattr(app, 'similarity_threshold_label'):
                    app.similarity_threshold_label.configure(text=f"{value:.2f}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "背景相似度阈值必须在0.5到1.0之间！")
        # === 新增：白色像素阈值更新 ===
        elif param_type == 'white':
            value = int(app.white_threshold_entry.get())
            if 1 <= value <= 10000:
                if hasattr(app, 'white_threshold_var'):
                    app.white_threshold_var.set(value)
                app.white_pixel_threshold = value
                if hasattr(app, 'white_threshold_label'):
                    app.white_threshold_label.configure(text=f"{value}")
                save_parameters_to_cache(app)
            else:
                messagebox.showerror("错误", "白色像素阈值必须在1到10000之间！")
    except ValueError:
        messagebox.showerror("错误", "请输入有效的数值！")

# ----------------------------
# 更新间隔标签
# ----------------------------

def update_interval_label(app, value):
    value = float(value)
    app.interval_label.configure(text=f"{value:.1f}")
    app.interval_entry.delete(0, tk.END)
    app.interval_entry.insert(0, f"{value:.1f}")

# ----------------------------
# 更新红色阈值标签
# ----------------------------

def update_red_threshold_label(app, value):
    value = int(float(value))
    app.red_threshold_label.configure(text=f"{value}")
    app.red_threshold_entry.delete(0, tk.END)
    app.red_threshold_entry.insert(0, f"{value}")

# ----------------------------
# 更新暂停时长标签
# ----------------------------

def update_pause_duration_label(app, value):
    total_seconds = int(float(value))
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    app.pause_duration_label.configure(text=f"{minutes}:{seconds:02d}")

# === 新增：更新相似度阈值标签 ===
def update_similarity_threshold_label(app, value):
    value = float(value)
    if hasattr(app, 'similarity_threshold_label'):
        app.similarity_threshold_label.configure(text=f"{value:.2f}")
    if hasattr(app, 'similarity_threshold_entry'):
        app.similarity_threshold_entry.delete(0, tk.END)
        app.similarity_threshold_entry.insert(0, f"{value:.2f}")

# === 新增：更新白色像素阈值标签 ===
def update_white_threshold_label(app, value):
    value = int(float(value))
    if hasattr(app, 'white_threshold_label'):
        app.white_threshold_label.configure(text=f"{value}")
    if hasattr(app, 'white_threshold_entry'):
        app.white_threshold_entry.delete(0, tk.END)
        app.white_threshold_entry.insert(0, f"{value}")

# ============================================
# 区域设置函数
# ============================================

# ----------------------------
# 从文本设置区域
# ----------------------------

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

# === 新增：从文本设置全屏覆盖区域 ===
def set_fullscreen_region_from_text(app):
    text = app.fullscreen_region_text.get().strip()
    if not text:
        messagebox.showwarning("警告", "请输入全屏覆盖区域坐标文本！")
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
                app.fullscreen_cover_region = (x1, y1, width, height)
                app.log_message(f"从文本设置全屏覆盖区域成功: ({x1}, {y1}, {width}x{height})")
                save_fullscreen_region_to_cache(app, x1, y1, width, height)
            else:
                messagebox.showerror("错误", "坐标与尺寸不匹配！")
        except ValueError:
            messagebox.showerror("错误", "坐标格式不正确！")
    else:
        messagebox.showerror("错误", "无法解析区域坐标！\n请使用格式: (x1=123, y1=456, x2=789, y2=1011，123x456)")

# ============================================
# 背景模板管理
# ============================================

# ----------------------------
# 从文件加载背景模板
# ----------------------------

def load_background_templates_from_files(app):
    for i in range(3):
        file_path = os.path.join(app.current_directory, f"reference{i+1}.png")
        if os.path.exists(file_path):
            try:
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
    for i in range(3):
        app.root.after(0, app.update_background_display, i)

# ----------------------------
# 保存背景模板到文件
# ----------------------------

def save_background_template_to_file(app, index):
    if app.background_templates[index] is not None:
        file_path = os.path.join(app.current_directory, f"reference{index+1}.png")
        try:
            success = cv2.imwrite(file_path, app.background_templates[index])
            if success:
                app.log_message(f"✅ 参照背景 {index+1} 已保存至 {file_path}")
            else:
                app.log_message(f"❌ 保存参照背景 {index+1} 失败")
        except Exception as e:
            app.log_message(f"❌ 保存参照背景 {index+1} 时出错: {e}")
