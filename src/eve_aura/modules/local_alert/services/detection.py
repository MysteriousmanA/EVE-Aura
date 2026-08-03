import cv2
import numpy as np

LOWER_RED1 = np.array([0, 50, 50], dtype=np.uint8)
UPPER_RED1 = np.array([10, 255, 255], dtype=np.uint8)
LOWER_RED2 = np.array([170, 50, 50], dtype=np.uint8)
UPPER_RED2 = np.array([180, 255, 255], dtype=np.uint8)


def _ensure_mask_buffers(app, h, w):
    """Ensure reusable mask buffers exist to reduce allocations."""
    try:
        buf = getattr(app, "_ip_buffers", None)
        if not buf or buf.get("shape") != (h, w):
            buf = {
                "shape": (h, w),
                "mask1": np.empty((h, w), dtype=np.uint8),
                "mask2": np.empty((h, w), dtype=np.uint8),
            }
            app._ip_buffers = buf
        return buf
    except Exception:
        return None


def count_red_pixels_only(image):
    try:
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        mask1 = cv2.inRange(hsv, LOWER_RED1, UPPER_RED1)
        mask2 = cv2.inRange(hsv, LOWER_RED2, UPPER_RED2)
        red_mask = cv2.bitwise_or(mask1, mask2)
        return int(cv2.countNonZero(red_mask))
    except Exception as e:
        print(f"Red pixel count error: {str(e)}")
        return 0
