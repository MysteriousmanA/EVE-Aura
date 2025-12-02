# image_processor.py
import cv2
import numpy as np
import pyautogui
import winsound
import threading
import time
import os
from config_manager import save_background_template_to_file, save_parameters_to_cache
def set_background_template(app, index):
    if hasattr(app, 'last_screenshot_cv') and app.last_screenshot_cv is not None:
        app.background_templates[index] = app.last_screenshot_cv.copy()
        app.log_message(f"✅ 参照背景 {index+1} 已设置")
        app.root.after(0, app.update_background_display, index)
        save_background_template_to_file(app, index)
    else:
        from tkinter import messagebox
        messagebox.showinfo("提示", "当前没有可设置为背景的图像。\n请先开始监控并等待图像显示。")
def calculate_image_similarity(img1, img2):
    if img1 is None or img2 is None:
        return 0.0
    if img1.shape != img2.shape:
        img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]), interpolation=cv2.INTER_AREA)
    if len(img1.shape) == 3:
        img1_gray = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    else:
        img1_gray = img1
    if len(img2.shape) == 3:
        img2_gray = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)
    else:
        img2_gray = img2
    res = cv2.matchTemplate(img1_gray, img2_gray, cv2.TM_CCOEFF_NORMED)
    similarity = np.max(res)
    return similarity
def count_red_pixels_only(image):
    try:
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        lower_red1 = np.array([0, 50, 50])
        upper_red1 = np.array([10, 255, 255])
        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        lower_red2 = np.array([170, 50, 50])
        upper_red2 = np.array([180, 255, 255])
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        red_mask = cv2.bitwise_or(mask1, mask2)
        red_pixel_count = cv2.countNonZero(red_mask)
        return red_pixel_count
    except Exception as e:
        print(f"Red pixel count error: {str(e)}")
        return 0
def monitoring_loop(app):
    while app.is_monitoring:
        try:
            if app.capture_region:
                x, y, w, h = app.capture_region
                screenshot = pyautogui.screenshot(region=(x, y, w, h))
                screenshot_cv = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
                app.last_screenshot_cv = screenshot_cv.copy()
                app.root.after(0, app.update_display, screenshot_cv)
                detections = []
                try:
                    app.red_pixel_threshold = app.red_threshold_var.get()
                    red_count = count_red_pixels_only(screenshot_cv)
                    if red_count >= app.red_pixel_threshold:
                        detections.append({
                            'type': 'red_only',
                            'name': '红色像素',
                            'red_count': red_count,
                            'red_threshold': app.red_pixel_threshold
                        })
                except Exception as e:
                    app.log_message(f"检测出错: {str(e)}")
                if detections:
                    if app.is_paused and time.time() < app.pause_end_time:
                        remaining_time = int(app.pause_end_time - time.time())
                        app.log_message(f"⏸️ (暂停中，剩余 {remaining_time} 秒) 检测到红色区域，已抑制警报")
                    else:
                        should_alert = True
                        for i, bg_template in enumerate(app.background_templates):
                            if bg_template is not None:
                                similarity = calculate_image_similarity(bg_template, screenshot_cv)
                                if similarity > app.background_similarity_threshold:
                                    app.log_message(f"⚠️ 检测到与参照背景 {i+1} 相似 (相似度: {similarity:.2%})，抑制警报")
                                    should_alert = False
                                    break
                        if should_alert:
                            for detection in detections:
                                trigger_alert(app, detection)
            time.sleep(app.check_interval)
        except Exception as e:
            app.log_message(f"监控过程中出现错误: {str(e)}")
            time.sleep(1)
def trigger_alert(app, detection):
    alert_message = f"⚠️ 检测到红色区域! 红色像素: {detection['red_count']}, 阈值: {detection['red_threshold']}"
    app.log_message(alert_message)
    try:
        winsound.Beep(1000, 500)
    except:
        pass
def force_quit(app):
    app.user_initiated_exit = True
    app.is_monitoring = False
    if app.monitoring_thread:
        app.monitoring_thread.join(timeout=0.1)
    if app.tray_icon:
        try:
            app.tray_icon.stop()
        except:
            pass
    app.root.destroy()
def pause_alerting(app):
    if not app.is_monitoring:
        from tkinter import messagebox
        messagebox.showwarning("警告", "请先开始预警！")
        return
    pause_seconds = app.pause_duration_var.get()
    app.is_paused = True
    app.pause_end_time = time.time() + pause_seconds
    toggle_monitoring(app)
    app.pause_btn.configure(style='Gray.TButton')
    minutes = pause_seconds // 60
    seconds = pause_seconds % 60
    app.log_message(f"⏸️ 预警已暂停 {minutes}分{seconds}秒")
    def resume_after_pause():
        time.sleep(pause_seconds)
        app.root.after(0, _resume_alerting_if_still_paused, app)
    threading.Thread(target=resume_after_pause, daemon=True).start()
def _resume_alerting_if_still_paused(app):
    if app.is_paused:
        app.is_paused = False
        app.pause_end_time = None
        toggle_monitoring(app)
        app.log_message("▶️ 预警暂停时间结束，已自动恢复")
        app.pause_btn.configure(style='Green.TButton')
def _resume_alerting(app):
    app.is_paused = False
    app.pause_end_time = None
    toggle_monitoring(app)
    app.log_message("▶️ 预警已由用户手动恢复")
    app.pause_btn.configure(style='Green.TButton')
def toggle_monitoring(app):
    if not app.capture_region:
        from tkinter import messagebox
        messagebox.showwarning("警告", "请先设置捕捉区域！")
        return
    if app.is_paused and app.toggle_btn.cget('text') == "开始预警":
        _resume_alerting(app)
        return
    if not app.is_monitoring:
        app.is_monitoring = True
        app.toggle_btn.configure(text="停止预警", style='Red.TButton')
        app.set_region_btn.configure(state="disabled")
        if hasattr(app, 'text_set_btn'):
            app.text_set_btn.configure(state="disabled")
        if hasattr(app, 'manual_set_region_btn'):
            app.manual_set_region_btn.configure(state="disabled")
        app.check_interval = app.interval_var.get()
        app.red_pixel_threshold = app.red_threshold_var.get()
        save_parameters_to_cache(app)
        app.monitoring_thread = threading.Thread(target=app.monitoring_loop, daemon=True)
        app.monitoring_thread.start()
        app.log_message(f"开始红色像素预警监控...")
        app.log_message(f"红色像素阈值: {app.red_pixel_threshold}")
        # === 新增：开始监控时，如果选项启用，则显示区域框 ===
        if hasattr(app, 'region_overlay') and app.show_region_overlay_var.get():
            app.region_overlay.show()
        if app.is_hidden and app.tray_icon:
            try:
                app.tray_icon.stop()
            except:
                pass
            from ui_and_utils import create_tray_icon
            app.tray_icon = create_tray_icon(app)
            threading.Thread(target=app.tray_icon.run, daemon=True).start()
    else:
        app.is_monitoring = False
        app.toggle_btn.configure(text="开始预警", style='Green.TButton')
        app.set_region_btn.configure(state="normal")
        if hasattr(app, 'text_set_btn'):
            app.text_set_btn.configure(state="normal")
        if hasattr(app, 'manual_set_region_btn'):
            app.manual_set_region_btn.configure(state="normal")
        if app.monitoring_thread:
            app.monitoring_thread = None
        # === 新增：停止监控时，隐藏区域框 ===
        if hasattr(app, 'region_overlay'):
            app.region_overlay.hide()
        if app.is_hidden and app.tray_icon:
            try:
                app.tray_icon.stop()
            except:
                pass
            from ui_and_utils import create_tray_icon
            app.tray_icon = create_tray_icon(app)
            threading.Thread(target=app.tray_icon.run, daemon=True).start()
