# image_processor.py
import cv2
import numpy as np
import pyautogui
import math
import threading
import time
import os
from config_manager import save_background_template_to_file, save_parameters_to_cache

# ============================================
# 背景模板设置函数
# ============================================

def set_background_template(app, index):
    """设置参照背景模板"""
    if hasattr(app, 'last_screenshot_cv') and app.last_screenshot_cv is not None:
        app.background_templates[index] = app.last_screenshot_cv.copy()
        app.log_message(f"✅ 参照背景 {index+1} 已设置")
        app.root.after(0, app.update_background_display, index)
        save_background_template_to_file(app, index)
    else:
        from tkinter import messagebox
        messagebox.showinfo("提示", "当前没有可设置为背景的图像。\n请先开始监控并等待图像显示。")

# ============================================
# 图像处理函数
# ============================================

def calculate_image_similarity(img1, img2):
    """计算两张图像的相似度"""
    if img1 is None or img2 is None:
        return 0.0
    
    # 调整图像尺寸一致
    if img1.shape != img2.shape:
        img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]), interpolation=cv2.INTER_AREA)
    
    # 转换为灰度图
    if len(img1.shape) == 3:
        img1_gray = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    else:
        img1_gray = img1
        
    if len(img2.shape) == 3:
        img2_gray = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)
    else:
        img2_gray = img2
    
    # 使用模板匹配计算相似度
    res = cv2.matchTemplate(img1_gray, img2_gray, cv2.TM_CCOEFF_NORMED)
    similarity = np.max(res)
    return similarity

def count_red_pixels_only(image):
    """统计图像中的红色像素数量"""
    try:
        # 转换为HSV色彩空间
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        
        # 定义红色范围（HSV空间）
        lower_red1 = np.array([0, 50, 50])
        upper_red1 = np.array([10, 255, 255])
        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        
        lower_red2 = np.array([170, 50, 50])
        upper_red2 = np.array([180, 255, 255])
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        
        # 合并两个红色范围的掩码
        red_mask = cv2.bitwise_or(mask1, mask2)
        
        # 统计红色像素数量
        red_pixel_count = cv2.countNonZero(red_mask)
        return red_pixel_count
    except Exception as e:
        print(f"Red pixel count error: {str(e)}")
        return 0

# ============================================
# 音频警报函数 (使用Pygame替代winsound)
# ============================================

def init_pygame_audio():
    """初始化Pygame音频系统"""
    try:
        import pygame
        # 如果已经初始化，先退出
        if pygame.mixer.get_init():
            pygame.mixer.quit()
        
        # 使用较小的缓冲区减少延迟
        pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
        return True
    except Exception as e:
        print(f"Pygame audio init failed: {e}")
        return False

def generate_beep_sound(frequency=1000, duration=0.5, volume=0.5, sample_rate=22050):
    """生成蜂鸣声音频数据"""
    try:
        import pygame
        import numpy as np
        
        # 生成正弦波
        samples = int(sample_rate * duration)
        buffer = np.zeros((samples,), dtype=np.int16)
        
        for i in range(samples):
            # 生成正弦波，并添加轻微衰减避免爆音
            sample = volume * 32767 * math.sin(2 * math.pi * frequency * i / sample_rate)
            # 添加包络避免爆音
            envelope = 1.0
            if i < sample_rate * 0.05:  # 前50ms淡入
                envelope = i / (sample_rate * 0.05)
            elif i > samples - sample_rate * 0.05:  # 后50ms淡出
                envelope = (samples - i) / (sample_rate * 0.05)
            
            buffer[i] = int(sample * envelope)
        
        # 创建Pygame声音对象
        sound = pygame.mixer.Sound(buffer=buffer)
        return sound
    except Exception as e:
        print(f"Generate beep sound failed: {e}")
        return None

def play_alert_sound_pygame():
    """使用Pygame播放警报声音"""
    try:
        import pygame
        
        # 确保音频系统已初始化
        if not pygame.mixer.get_init():
            if not init_pygame_audio():
                return False
        
        # 生成警报声音（两种频率交替，更明显）
        sound1 = generate_beep_sound(frequency=1000, duration=0.2, volume=0.3)
        sound2 = generate_beep_sound(frequency=1200, duration=0.2, volume=0.3)
        
        if sound1 and sound2:
            # 播放两次不同频率的声音
            sound1.play()
            pygame.time.wait(200)  # 等待第一个声音播放完成
            sound2.play()
            pygame.time.wait(200)  # 等待第二个声音播放完成
            return True
        
        return False
        
    except Exception as e:
        print(f"Pygame alert sound failed: {e}")
        # 尝试重新初始化音频系统
        try:
            import pygame
            pygame.mixer.quit()
            init_pygame_audio()
        except:
            pass
        return False

def play_alert_sound_fallback():
    """备用音频播放方法"""
    try:
        # 尝试使用系统默认声音
        import winsound
        winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS)
        return True
    except:
        return False

def show_alert_notification(app, message):
    """显示系统通知作为备用警报"""
    try:
        # 方法1：使用 win10toast
        try:
            from win10toast import ToastNotifier
            toaster = ToastNotifier()
            toaster.show_toast("EVE本地预警", message, duration=3, threaded=True)
            return True
        except:
            pass
        
        # 方法2：闪烁窗口标题
        try:
            original_title = app.root.title()
            def flash_title():
                for i in range(6):
                    new_title = "⚠️ 警报! ⚠️" if i % 2 == 0 else original_title
                    app.root.title(new_title)
                    time.sleep(0.5)
                app.root.title(original_title)
            
            threading.Thread(target=flash_title, daemon=True).start()
            return True
        except:
            pass
            
        return False
    except:
        return False

# ============================================
# 监控循环函数
# ============================================

def monitoring_loop(app):
    """主监控循环"""
    # 预初始化音频系统
    init_pygame_audio()
    
    while app.is_monitoring:
        try:
            if app.capture_region:
                # 截取屏幕区域
                x, y, w, h = app.capture_region
                screenshot = pyautogui.screenshot(region=(x, y, w, h))
                screenshot_cv = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
                
                # 更新显示和保存截图
                app.last_screenshot_cv = screenshot_cv.copy()
                app.root.after(0, app.update_display, screenshot_cv)
                
                # 检测红色像素
                detections = []
                try:
                    app.red_pixel_threshold = app.red_threshold_var.get()
                    red_count = count_red_pixels_only(screenshot_cv)
                    
                    # 检查是否达到红色像素阈值
                    if red_count >= app.red_pixel_threshold:
                        detections.append({
                            'type': 'red_only',
                            'name': '红色像素',
                            'red_count': red_count,
                            'red_threshold': app.red_pixel_threshold
                        })
                except Exception as e:
                    app.log_message(f"检测出错: {str(e)}")
                
                # 处理检测结果
                if detections:
                    # 检查是否处于暂停状态
                    if app.is_paused and time.time() < app.pause_end_time:
                        remaining_time = int(app.pause_end_time - time.time())
                        app.log_message(f"⏸️ (暂停中，剩余 {remaining_time} 秒) 检测到红色区域，已抑制警报")
                    else:
                        should_alert = True
                        
                        # 检查是否与背景模板相似
                        for i, bg_template in enumerate(app.background_templates):
                            if bg_template is not None:
                                similarity = calculate_image_similarity(bg_template, screenshot_cv)
                                if similarity > app.background_similarity_threshold:
                                    app.log_message(f"⚠️ 检测到与参照背景 {i+1} 相似 (相似度: {similarity:.2%})，抑制警报")
                                    should_alert = False
                                    break
                        
                        # 触发警报
                        if should_alert:
                            for detection in detections:
                                trigger_alert(app, detection)
            
            # 等待下次检查
            time.sleep(app.check_interval)
            
        except Exception as e:
            app.log_message(f"监控过程中出现错误: {str(e)}")
            time.sleep(1)

# ============================================
# 警报处理函数
# ============================================

def trigger_alert(app, detection):
    """触发警报"""
    alert_message = f"⚠️ 检测到红色区域! 红色像素: {detection['red_count']}, 阈值: {detection['red_threshold']}"
    app.log_message(alert_message)
    
    # 首先尝试使用Pygame播放警报声音
    sound_played = play_alert_sound_pygame()
    
    # 如果Pygame失败，尝试备用方法
    if not sound_played:
        app.log_message("🔇 Pygame音频播放失败，尝试备用方法")
        sound_played = play_alert_sound_fallback()
    
    # 如果所有音频方法都失败，使用视觉通知
    if not sound_played:
        app.log_message("🔇 所有音频方法失败，使用视觉警报")
        notification_shown = show_alert_notification(app, alert_message)
        
        if not notification_shown:
            app.log_message("❌ 所有警报方法都失败了")

# ============================================
# 应用程序控制函数
# ============================================

def force_quit(app):
    """强制退出应用程序"""
    app.user_initiated_exit = True
    app.is_monitoring = False
    
    # 清理Pygame音频
    try:
        import pygame
        if pygame.mixer.get_init():
            pygame.mixer.quit()
    except:
        pass
    
    # 等待监控线程结束
    if app.monitoring_thread:
        app.monitoring_thread.join(timeout=0.1)
    
    # 停止系统托盘图标
    if app.tray_icon:
        try:
            app.tray_icon.stop()
        except:
            pass
    
    # 销毁主窗口
    app.root.destroy()

# ============================================
# 暂停和恢复功能
# ============================================

def pause_alerting(app):
    """暂停警报功能"""
    if not app.is_monitoring:
        from tkinter import messagebox
        messagebox.showwarning("警告", "请先开始预警！")
        return
    
    # 设置暂停参数
    pause_seconds = app.pause_duration_var.get()
    app.is_paused = True
    app.pause_end_time = time.time() + pause_seconds
    
    # 更新界面状态
    toggle_monitoring(app)
    app.pause_btn.configure(style='Gray.TButton')
    
    # 显示暂停信息
    minutes = pause_seconds // 60
    seconds = pause_seconds % 60
    app.log_message(f"⏸️ 预警已暂停 {minutes}分{seconds}秒")
    
    # 创建恢复线程
    def resume_after_pause():
        time.sleep(pause_seconds)
        app.root.after(0, _resume_alerting_if_still_paused, app)
    
    threading.Thread(target=resume_after_pause, daemon=True).start()

def _resume_alerting_if_still_paused(app):
    """自动恢复警报（暂停时间结束）"""
    if app.is_paused:
        app.is_paused = False
        app.pause_end_time = None
        toggle_monitoring(app)
        app.log_message("▶️ 预警暂停时间结束，已自动恢复")
        app.pause_btn.configure(style='Green.TButton')

def _resume_alerting(app):
    """手动恢复警报"""
    app.is_paused = False
    app.pause_end_time = None
    toggle_monitoring(app)
    app.log_message("▶️ 预警已由用户手动恢复")
    app.pause_btn.configure(style='Green.TButton')

# ============================================
# 监控状态切换函数
# ============================================

def toggle_monitoring(app):
    """切换监控状态（开始/停止）"""
    if not app.capture_region:
        from tkinter import messagebox
        messagebox.showwarning("警告", "请先设置捕捉区域！")
        return
    
    # 处理暂停状态下的恢复
    if app.is_paused and app.toggle_btn.cget('text') == "开始预警":
        _resume_alerting(app)
        return
    
    # 开始监控
    if not app.is_monitoring:
        app.is_monitoring = True
        app.toggle_btn.configure(text="停止预警", style='Red.TButton')
        
        # 预初始化音频系统
        init_pygame_audio()
        
        # 禁用区域设置按钮
        app.set_region_btn.configure(state="disabled")
        if hasattr(app, 'text_set_btn'):
            app.text_set_btn.configure(state="disabled")
        if hasattr(app, 'manual_set_region_btn'):
            app.manual_set_region_btn.configure(state="disabled")
        
        # 更新参数
        app.check_interval = app.interval_var.get()
        app.red_pixel_threshold = app.red_threshold_var.get()
        save_parameters_to_cache(app)
        
        # 启动监控线程
        app.monitoring_thread = threading.Thread(target=app.monitoring_loop, daemon=True)
        app.monitoring_thread.start()
        
        # 记录日志
        app.log_message(f"开始红色像素预警监控...")
        app.log_message(f"红色像素阈值: {app.red_pixel_threshold}")
        
        # 显示区域框（如果启用）
        if hasattr(app, 'region_overlay') and app.show_region_overlay_var.get():
            app.region_overlay.show()
        
        # 更新系统托盘图标
        if app.is_hidden and app.tray_icon:
            try:
                app.tray_icon.stop()
            except:
                pass
            from ui_and_utils import create_tray_icon
            app.tray_icon = create_tray_icon(app)
            threading.Thread(target=app.tray_icon.run, daemon=True).start()
    
    # 停止监控
    else:
        app.is_monitoring = False
        app.toggle_btn.configure(text="开始预警", style='Green.TButton')
        
        # 启用区域设置按钮
        app.set_region_btn.configure(state="normal")
        if hasattr(app, 'text_set_btn'):
            app.text_set_btn.configure(state="normal")
        if hasattr(app, 'manual_set_region_btn'):
            app.manual_set_region_btn.configure(state="normal")
        
        # 清理监控线程
        if app.monitoring_thread:
            app.monitoring_thread = None
        
        # 隐藏区域框
        if hasattr(app, 'region_overlay'):
            app.region_overlay.hide()
        
        # 清理Pygame音频
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.quit()
        except:
            pass
        
        # 更新系统托盘图标
        if app.is_hidden and app.tray_icon:
            try:
                app.tray_icon.stop()
            except:
                pass
            from ui_and_utils import create_tray_icon
            app.tray_icon = create_tray_icon(app)
            threading.Thread(target=app.tray_icon.run, daemon=True).start()
