# main.pyw

import warnings
warnings.filterwarnings("ignore", category=UserWarning, message="pkg_resources is deprecated")


import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import os
from datetime import datetime
import config_manager
import ui_and_utils as ui_utils
import image_processor
import pygame



# ============================================
# 主应用程序类
# ============================================

class GameAlertSystem:
    
    # ============================================
    # 初始化函数
    # ============================================
    
    def __init__(self):
        # 窗口设置
        self.root = tk.Tk()
        self.root.title("EVE小助手")
        self.root.geometry("1050x761")
        
        # 监控状态
        self.is_monitoring = False
        self.monitoring_thread = None
        self.capture_region = None
        self.is_paused = False
        self.pause_end_time = None
        
        # 系统设置
        self.current_directory = os.getcwd()
        self.tray_icon = None
        self.is_hidden = False
        self.is_topmost = False
        self.user_initiated_exit = False
        
        # 图像相关
        self.screenshot_image = None
        self.detection_result = None
        self.last_screenshot_cv = None
        self.background_templates = [None, None, None]
        self.background_template_tks = [None, None, None]
        
        # 参数设置
        self.check_interval = 0.5
        self.red_pixel_threshold = 3
        self.background_similarity_threshold = 0.95
        
        # === 新增：防全屏覆盖参数 ===
        self.fullscreen_cover_region = None
        self.white_pixel_threshold = 1000
        self.anti_fullscreen_enabled = False
        
        # === 新增：预警时弹出窗口参数 ===
        self.alert_popup_window_enabled = True  # 默认开启
        
        # 界面变量
        self.minimize_to_tray_enabled = tk.BooleanVar(value=False)
        self.background_exit_notification_enabled = tk.BooleanVar(value=False)
        self.show_log_enabled = tk.BooleanVar(value=True)
        self.pause_duration_var = tk.IntVar(value=60)
        self.interval_var = tk.DoubleVar(value=self.check_interval)
        self.red_threshold_var = tk.IntVar(value=self.red_pixel_threshold)
        self.show_region_overlay_var = tk.BooleanVar(value=False)
        self.similarity_threshold_var = tk.DoubleVar(value=self.background_similarity_threshold)  # 新增相似度阈值变量
        
        # === 新增：防全屏覆盖界面变量 ===
        self.white_threshold_var = tk.IntVar(value=self.white_pixel_threshold)
        self.anti_fullscreen_var = tk.BooleanVar(value=self.anti_fullscreen_enabled)
        
        # === 新增：预警时弹出窗口界面变量 ===
        self.alert_popup_window_var = tk.BooleanVar(value=self.alert_popup_window_enabled)
        
        # UI组件
        self.display_canvas = None
        self.background_canvases = []
        self.status_text = None
        self.toggle_btn = None
        self.pause_btn = None
        self.force_quit_btn = None
        self.set_region_btn = None
        self.region_text = None
        self.interval_label = None
        self.red_threshold_label = None
        self.interval_entry = None
        self.red_threshold_entry = None
        self.pause_duration_label = None
        self.pause_duration_scale = None
        self.tray_checkbox = None
        self.notification_checkbox = None
        self.show_log_checkbox = None
        self.text_set_btn = None
        self.manual_set_region_btn = None
        self.topmost_btn = None
        self.similarity_threshold_label = None  # 新增相似度阈值标签
        self.similarity_threshold_entry = None  # 新增相似度阈值输入框
        
        # === 新增：防全屏覆盖UI组件 ===
        self.fullscreen_region_text = None
        self.white_threshold_label = None
        self.white_threshold_entry = None
        self.set_fullscreen_region_btn = None
        self.manual_set_fullscreen_region_btn = None
        self.anti_fullscreen_checkbox = None
        
        # === 新增：预警时弹出窗口UI组件 ===
        self.alert_popup_checkbox = None
        
        # 初始化设置
        self.root.protocol('WM_DELETE_WINDOW', self.on_closing)
        ui_utils.setup_ui(self)
        config_manager.load_region_from_cache(self)
        config_manager.load_parameters_from_cache(self)
        config_manager.load_background_templates_from_files(self)
        self.update_close_protocol()
        
        # 自动开始监控（如果有区域设置）
        if self.capture_region is not None:
            self.root.after(100, self.toggle_monitoring)

    # ============================================
    # 窗口管理函数
    # ============================================
    
    def update_close_protocol(self):
        if self.minimize_to_tray_enabled.get():
            self.root.protocol('WM_DELETE_WINDOW', self.minimize_to_tray)
        else:
            self.root.protocol('WM_DELETE_WINDOW', self.root.destroy)

    def on_closing(self):
        config_manager.save_window_size_to_cache(self)
        if self.minimize_to_tray_enabled.get():
            self.minimize_to_tray()
        else:
            self.user_initiated_exit = True
            self.root.destroy()

    def minimize_to_tray(self):
        ui_utils.minimize_to_tray(self)

    def show_window(self):
        ui_utils.show_window(self)

    def quit_application(self):
        ui_utils.quit_application(self)

    # ============================================
    # 系统托盘功能
    # ============================================
    
    def start_monitoring_from_tray(self):
        ui_utils.start_monitoring_from_tray(self)

    def stop_monitoring_from_tray(self):
        ui_utils.stop_monitoring_from_tray(self)

    # ============================================
    # 设置变更处理
    # ============================================
    
    def on_tray_setting_change(self):
        config_manager.save_parameters_to_cache(self)
        self.update_close_protocol()

    def on_show_log_setting_change(self):
        config_manager.save_parameters_to_cache(self)
        if not self.show_log_enabled.get():
            self.status_text.delete(1.0, tk.END)

    # ============================================
    # 参数更新函数
    # ============================================
    
    def update_parameter_from_entry(self, param_type):
        config_manager.update_parameter_from_entry(self, param_type)

    def update_interval_label(self, value):
        config_manager.update_interval_label(self, value)

    def update_red_threshold_label(self, value):
        config_manager.update_red_threshold_label(self, value)

    def update_pause_duration_label(self, value):
        config_manager.update_pause_duration_label(self, value)

    # ============================================
    # 新增：相似度阈值标签更新函数
    # ============================================
    
    def update_similarity_threshold_label(self, value):
        config_manager.update_similarity_threshold_label(self, value)

    # === 新增：白色像素阈值标签更新函数 ===
    def update_white_threshold_label(self, value):
        config_manager.update_white_threshold_label(self, value)

    # ============================================
    # 日志和显示函数
    # ============================================
    
    def log_message(self, message):
        ui_utils.log_message(self, message)

    def update_display(self, image):
        ui_utils.update_display(self, image)

    def update_background_display(self, index):
        ui_utils.update_background_display(self, index)

    # ============================================
    # 图像处理相关函数
    # ============================================
    
    def set_background_template(self, index):
        image_processor.set_background_template(self, index)

    def calculate_image_similarity(self, img1, img2):
        return image_processor.calculate_image_similarity(img1, img2)

    # ============================================
    # 监控和预警功能
    # ============================================
    
    def monitoring_loop(self):
        image_processor.monitoring_loop(self)

    def trigger_alert(self, detection):
        image_processor.trigger_alert(self, detection)

    def force_quit(self):
        image_processor.force_quit(self)

    def toggle_topmost(self):
        ui_utils.toggle_topmost(self)

    def pause_alerting(self):
        image_processor.pause_alerting(self)

    def _resume_alerting_if_still_paused(self):
        image_processor._resume_alerting_if_still_paused(self)

    def _resume_alerting(self):
        image_processor._resume_alerting(self)

    def toggle_monitoring(self):
        image_processor.toggle_monitoring(self)

    # ============================================
    # 区域设置功能
    # ============================================
    
    def _open_region_selector_from_main(self):
        ui_utils.open_region_selector_from_main(self)

    def set_capture_region(self):
        ui_utils.set_capture_region(self)

    # === 新增：全屏覆盖区域设置功能 ===
    def set_fullscreen_cover_region(self):
        ui_utils.set_fullscreen_cover_region(self)

    def _open_fullscreen_region_selector_from_main(self):
        ui_utils.open_fullscreen_region_selector_from_main(self)

    # ============================================
    # 主运行函数
    # ============================================
    
    def run(self):
        self.root.mainloop()

# ============================================
# 程序入口点
# ============================================

def main():
    app = GameAlertSystem()
    app.run()

if __name__ == "__main__":
    main()
