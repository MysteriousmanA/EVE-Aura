# tray_icon_handler.py
import threading
import winsound
import pystray
from PIL import Image

def create_tray_icon(app):
    start_text = "🟢 开始预警"
    stop_text = "🔴 停止预警"
    menu_items = [
        pystray.MenuItem('显示窗口', lambda icon, item: show_window(app), default=True),
        pystray.MenuItem(start_text, lambda icon, item: start_monitoring_from_tray(app), enabled=not app.is_monitoring and app.capture_region is not None),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(stop_text, lambda icon, item: stop_monitoring_from_tray(app), enabled=app.is_monitoring),
        pystray.MenuItem('退出', lambda icon, item: quit_application(app))
    ]
    menu = pystray.Menu(*menu_items)
    try:
        image = Image.open("icon.png")
    except:
        image = Image.new('RGB', (32, 32), 'white')
    return pystray.Icon("GameAlertSystem", image, "EVE本地预警", menu)

def minimize_to_tray(app):
    app.root.withdraw()
    app.is_hidden = True
    app.tray_icon = create_tray_icon(app)
    threading.Thread(target=app.tray_icon.run, daemon=True).start()

def show_window(app):
    if app.is_hidden:
        app.root.deiconify()
        app.is_hidden = False
        app.user_initiated_exit = False
        if app.tray_icon:
             try:
                 app.tray_icon.stop()
             except Exception as e:
                 pass
             finally:
                 app.tray_icon = None

def start_monitoring_from_tray(app):
    if not app.capture_region:
        print("无法开始预警：请先设置捕捉区域。")
        return
    if not app.is_monitoring:
        app.is_monitoring = True
        app.root.after(0, lambda: app.toggle_btn.configure(text="停止预警", style='Red.TButton'))
        app.check_interval = app.interval_var.get()
        app.red_pixel_threshold = app.red_threshold_var.get()
        app.white_pixel_threshold = app.white_threshold_var.get()
        app.monitoring_thread = threading.Thread(target=app.monitoring_loop, daemon=True)
        app.monitoring_thread.start()
        app.log_message(f"开始红色像素预警监控...")
        app.log_message(f"红色像素阈值: {app.red_pixel_threshold}, 白色像素阈值: {app.white_pixel_threshold}")
        if app.is_hidden and app.tray_icon:
            try:
                app.tray_icon.stop()
            except:
                pass
            app.tray_icon = create_tray_icon(app)
            threading.Thread(target=app.tray_icon.run, daemon=True).start()
        app.log_message("预警已从托盘开始")

def stop_monitoring_from_tray(app):
    if app.is_monitoring:
        app.is_monitoring = False
        app.root.after(0, lambda: app.toggle_btn.configure(text="开始预警", style='Green.TButton'))
        app.monitoring_thread = None
        app.log_message("停止预警监控")
        if app.is_hidden and app.tray_icon:
            try:
                app.tray_icon.stop()
            except:
                pass
            app.tray_icon = create_tray_icon(app)
            threading.Thread(target=app.tray_icon.run, daemon=True).start()
        app.log_message("预警已从托盘停止")

def quit_application(app):
    app.user_initiated_exit = True
    app.is_monitoring = False
    if app.monitoring_thread:
        app.monitoring_thread.join(timeout=1)
    notification_needed = (app.is_hidden and
                           app.user_initiated_exit and
                           app.background_exit_notification_enabled.get())
    if app.tray_icon:
        try:
            app.tray_icon.stop()
        except:
            pass
    if notification_needed:
        try:
            winsound.Beep(800, 300)
            winsound.Beep(600, 300)
            print("后台退出通知：预警已结束")
        except Exception as e:
            print(f"发送后台退出通知时出错: {e}")
    app.root.destroy()
