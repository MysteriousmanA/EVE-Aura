import tkinter as tk
from datetime import datetime
import threading
from eve_aura.utils.safe import safe_call


def _append_log(app, message):
    if not app.show_log_enabled.get():
        return
    timestamp = datetime.now().strftime("%H:%M:%S")
    safe_call(app.status_text.insert, tk.END, f"[{timestamp}] {message}\n")
    safe_call(app.status_text.see, tk.END)


def log_message(app, message):
    if threading.get_ident() != getattr(app, "ui_thread_id", None):
        safe_call(app.root.after, 0, _append_log, app, message)
    else:
        _append_log(app, message)
