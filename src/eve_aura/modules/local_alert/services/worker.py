"""Pure worker functions for local_alert image processing.

These functions are designed to run in a **subprocess** via
``ProcessPool.submit()``.  They MUST be:

- Defined at module level (required by ``spawn``-context pickling)
- Self-contained (import everything they need internally)
- Side-effect-free — they receive data and return results,
  never touching app state, UI, or the filesystem.
"""

from __future__ import annotations

from typing import Any, Dict

import cv2
import numpy as np

from multiprocessing.shared_memory import SharedMemory

# ── Red-detection colour-range constants (must match detection.py) ──
LOWER_RED1 = np.array([0, 50, 50], dtype=np.uint8)
UPPER_RED1 = np.array([10, 255, 255], dtype=np.uint8)
LOWER_RED2 = np.array([170, 50, 50], dtype=np.uint8)
UPPER_RED2 = np.array([180, 255, 255], dtype=np.uint8)


def _open_shm_frame(
    shm_name: str, shape: tuple, dtype: np.dtype
) -> np.ndarray:
    """Open a shared-memory block as a numpy ndarray, copying it into
    worker-local memory.  Workers get a fresh page so the producer is
    free to unlink immediately after the future is submitted.
    """
    shm = SharedMemory(name=shm_name)
    try:
        buf = shm.buf
        arr = np.ndarray(shape, dtype=dtype, buffer=buf)
        return arr.copy()  # detach from producer-owned memory
    finally:
        try:
            shm.close()
        except Exception:
            pass


def detect_red_pixels_shm(
    shm_name: str,
    shape: tuple,
    dtype: np.dtype,
    processing_scale: float = 0.5,
) -> Dict[str, Any]:
    """Shared-memory entry point used by :meth:`ProcessPool.submit_array`.

    Reconstructs the frame from shared memory, then runs the same
    pipeline as :func:`detect_red_pixels`.
    """
    try:
        frame_bgr = _open_shm_frame(shm_name, shape, dtype)
        return detect_red_pixels(frame_bgr, processing_scale=processing_scale)
    except Exception as exc:
        return {"red_count": 0, "total_pixels": 0, "error": str(exc)}


def detect_red_pixels(
    frame_bgr: np.ndarray,
    processing_scale: float = 0.5,
) -> Dict[str, Any]:
    """Detect red pixels in a BGR screen-capture frame.

    This is the **entire** compute-heavy pipeline extracted from
    ``forward_monitoring_loop`` / ``reverse_monitoring_loop``:

    1. Optional downscale (``cv2.resize`` INTER_AREA)
    2. BGR → HSV colour conversion
    3. Dual-range red masking (wraps both sides of the HSV hue wheel)
    4. Pixel count via ``cv2.countNonZero``

    Parameters
    ----------
    frame_bgr : np.ndarray
        Raw BGR screenshot (H×W×3, uint8).
    processing_scale : float
        Downscale factor (0 < scale ≤ 1.0).  0.5 = half resolution.

    Returns
    -------
    dict
        ``{"red_count": int, "total_pixels": int}`` on success, or
        ``{"red_count": 0, "total_pixels": 0, "error": str}`` on failure.
    """
    try:
        # -- downscale (optional) --
        if processing_scale and 0.0 < processing_scale < 1.0:
            proc_img = cv2.resize(
                frame_bgr,
                (0, 0),
                fx=processing_scale,
                fy=processing_scale,
                interpolation=cv2.INTER_AREA,
            )
        else:
            proc_img = frame_bgr

        # -- red-pixel detection --
        hsv = cv2.cvtColor(proc_img, cv2.COLOR_BGR2HSV)
        mask1 = cv2.inRange(hsv, LOWER_RED1, UPPER_RED1)
        mask2 = cv2.inRange(hsv, LOWER_RED2, UPPER_RED2)
        red_mask = cv2.bitwise_or(mask1, mask2)
        red_count = int(cv2.countNonZero(red_mask))
        total_pixels = proc_img.shape[0] * proc_img.shape[1]

        return {"red_count": red_count, "total_pixels": total_pixels}

    except Exception as exc:
        return {"red_count": 0, "total_pixels": 0, "error": str(exc)}
