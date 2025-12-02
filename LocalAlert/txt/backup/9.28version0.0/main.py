# main.py
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import os
from datetime import datetime
import config_manager
import region_selector
import tray_icon_handler
import image_processor
import ui_components
import pystray # Assuming pystray is still used here or moved

class GameAlertSystem:
    def __init__(self):
        """初始化EVE本地预警"""
        self.root = tk.Tk()
        self.root.title("EVE本地预警")
        self.root.geometry("1050x761")
        # 系统状态变量
        self.is_monitoring = False
        self.monitoring_thread = None
        self.capture_region = None
        self.current_directory = os.getcwd()
        self.tray_icon = None
        self.is_hidden = False
        self.screenshot_image = None
        self.detection_result = None
        self.is_topmost = False
        # 参数 (从配置管理器加载)
        self.check_interval = 0.5
        self.red_pixel_threshold = 3
        self.white_pixel_threshold = 2
        self.white_check_distance = 3
        self.minimize_to_tray_enabled = tk.BooleanVar(value=False)
        self.background_exit_notification_enabled = tk.BooleanVar(value=False)
        self.show_log_enabled = tk.BooleanVar(value=True)
        self.user_initiated_exit = False
        self.background_templates = [None, None, None]
        self.background_template_tks = [None, None, None]
        self.background_similarity_threshold = 0.95
        self.pause_duration_var = tk.IntVar(value=60)
        self.is_paused = False
        self.pause_end_time = None
        self.last_screenshot_cv = None # For setting background

        self.root.protocol('WM_DELETE_WINDOW', self.on_closing)

        # UI Components (will be set by setup_ui)
        self.display_canvas = None
        self.background_canvases = []
        self.status_text = None
        self.toggle_btn = None
        self.pause_btn = None
        self.force_quit_btn = None
        self.set_region_btn = None
        self.interval_var = tk.DoubleVar(value=self.check_interval)
        self.red_threshold_var = tk.IntVar(value=self.red_pixel_threshold)
        self.white_threshold_var = tk.IntVar(value=self.white_pixel_threshold)
        self.region_text = None
        self.interval_label = None
        self.red_threshold_label = None
        self.white_threshold_label = None
        self.interval_entry = None
        self.red_threshold_entry = None
        self.white_threshold_entry = None
        self.pause_duration_label = None
        self.pause_duration_scale = None
        self.tray_checkbox = None
        self.notification_checkbox = None
        self.show_log_checkbox = None

        self.setup_ui()
        config_manager.load_region_from_cache(self)
        config_manager.load_parameters_from_cache(self)
        config_manager.load_background_templates_from_files(self) # Call from config_manager
        self.update_close_protocol()

        # Auto-start if region is set
        if self.capture_region is not None:
            self.root.after(100, self.toggle_monitoring)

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

    def create_tray_icon(self):
        return tray_icon_handler.create_tray_icon(self)

    def minimize_to_tray(self):
        tray_icon_handler.minimize_to_tray(self)

    def show_window(self):
        tray_icon_handler.show_window(self)

    def start_monitoring_from_tray(self):
        tray_icon_handler.start_monitoring_from_tray(self)

    def stop_monitoring_from_tray(self):
        tray_icon_handler.stop_monitoring_from_tray(self)

    def quit_application(self):
        tray_icon_handler.quit_application(self)

    def setup_ui(self):
        ui_components.setup_ui(self)

    def _open_region_selector_from_main(self):
        region_selector.open_region_selector_from_main(self)

    def on_tray_setting_change(self):
        config_manager.save_parameters_to_cache(self) # Use imported module
        self.update_close_protocol()

    def on_show_log_setting_change(self):
        config_manager.save_parameters_to_cache(self) # Use imported module
        if not self.show_log_enabled.get():
            self.status_text.delete(1.0, tk.END)

    def update_parameter_from_entry(self, param_type):
        config_manager.update_parameter_from_entry(self, param_type)

    def update_interval_label(self, value):
        config_manager.update_interval_label(self, value)

    def update_red_threshold_label(self, value):
        config_manager.update_red_threshold_label(self, value)

    def update_white_threshold_label(self, value):
        config_manager.update_white_threshold_label(self, value)

    def update_pause_duration_label(self, value):
        config_manager.update_pause_duration_label(self, value)

    def log_message(self, message):
        ui_components.log_message(self, message)

    def update_display(self, image):
        ui_components.update_display(self, image)

    def update_background_display(self, index):
        ui_components.update_background_display(self, index)

    def set_background_template(self, index):
        image_processor.set_background_template(self, index)

    def calculate_image_similarity(self, img1, img2):
        return image_processor.calculate_image_similarity(img1, img2)

    def count_red_and_white_pixels(self, image):
        return image_processor.count_red_and_white_pixels(image, self.white_check_distance)

    def monitoring_loop(self):
        image_processor.monitoring_loop(self)

    def trigger_alert(self, detection):
        image_processor.trigger_alert(self, detection)

    def force_quit(self):
        image_processor.force_quit(self)

    def toggle_topmost(self):
        ui_components.toggle_topmost(self)

    def pause_alerting(self):
        image_processor.pause_alerting(self)

    def _resume_alerting_if_still_paused(self):
        image_processor._resume_alerting_if_still_paused(self)

    def _resume_alerting(self):
        image_processor._resume_alerting(self)

    def toggle_monitoring(self):
        image_processor.toggle_monitoring(self)

    def set_capture_region(self):
        region_selector.set_capture_region(self)

    def run(self):
        self.root.mainloop()

def main():
    app = GameAlertSystem()
    app.run()

if __name__ == "__main__":
    main()
