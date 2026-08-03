import tkinter as tk
import numpy as np
from PIL import Image, ImageTk
import cv2
from eve_aura.utils.safe import safe_call


def prepare_display_image(app, image_bgr):
    """Pre-process a BGR screenshot for display — safe to call from any thread.

    Performs resize + colour conversion + PIL conversion on the calling
    thread so that the UI-thread callback only has to create the
    PhotoImage and update the canvas.

    Uses the last-known canvas size cached by ``update_display`` (UI thread)
    to avoid calling ``winfo_width()`` / ``winfo_height()`` from a
    background thread.

    Returns:
        (pil_image, new_w, new_h) or (None, 0, 0) on failure.
    """
    if image_bgr is None:
        return None, 0, 0
    try:
        h, w = image_bgr.shape[:2]
        cw, ch = getattr(app, '_cached_display_size', (400, 150))
        scale = min(cw / w, ch / h, 1.0)
        nw, nh = int(w * scale), int(h * scale)

        resized = cv2.resize(image_bgr, (nw, nh), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(rgb)
        return pil_image, nw, nh
    except Exception:
        return None, 0, 0


def update_display(app, pil_image, nw, nh):
    """Render a pre-processed PIL image onto the display canvas.

    Must be called on the UI thread.  *pil_image* should be the result
    of ``prepare_display_image()`` (called on a background thread).
    """
    if pil_image is None:
        return

    def _render():
        canvas_width = app.display_canvas.winfo_width()
        canvas_height = app.display_canvas.winfo_height()
        if canvas_width <= 1:
            canvas_width = 400
        if canvas_height <= 1:
            canvas_height = 150
        app._cached_display_size = (canvas_width, canvas_height)

        # Only create the PhotoImage on the UI thread (tkinter requirement).
        app.screenshot_image = ImageTk.PhotoImage(pil_image)
        app.display_canvas.delete("all")
        x = (canvas_width - nw) // 2
        y = (canvas_height - nh) // 2
        app.display_canvas.create_image(x, y, anchor=tk.NW, image=app.screenshot_image)

    safe_call(_render)
