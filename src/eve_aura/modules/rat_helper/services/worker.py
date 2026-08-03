"""Pure worker functions for rat_helper image processing.

These functions run in subprocesses via ``ProcessPool.submit()``.
Same constraints as ``local_alert.services.worker`` — module-level,
self-contained, side-effect-free.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import cv2
import numpy as np

from multiprocessing.shared_memory import SharedMemory

DEFAULT_BLACK_COLOR_THRESHOLD = 30


def _open_shm_frame(
    shm_name: str, shape: Tuple, dtype: np.dtype
) -> np.ndarray:
    """Open a shared-memory block as a numpy ndarray, copying it into
    worker-local memory so the producer is free to unlink immediately.
    """
    shm = SharedMemory(name=shm_name)
    try:
        arr = np.ndarray(shape, dtype=dtype, buffer=shm.buf)
        return arr.copy()
    finally:
        try:
            shm.close()
        except Exception:
            pass


def detect_black_pixels_shm(
    shm_name: str,
    shape: Tuple,
    dtype: np.dtype,
    black_color_threshold: int = DEFAULT_BLACK_COLOR_THRESHOLD,
    return_mask: bool = False,
) -> Dict[str, Any]:
    """Shared-memory entry point used by :meth:`ProcessPool.submit_array`.

    Reconstructs the frame from shared memory then runs the same
    pipeline as :func:`detect_black_pixels`.
    """
    try:
        frame_bgr = _open_shm_frame(shm_name, shape, dtype)
        return detect_black_pixels(
            frame_bgr,
            black_color_threshold=black_color_threshold,
            return_mask=return_mask,
        )
    except Exception as exc:
        result = _empty(return_mask)
        result["error"] = str(exc)
        return result


def detect_black_pixels(
    frame_bgr: np.ndarray,
    black_color_threshold: int = DEFAULT_BLACK_COLOR_THRESHOLD,
    return_mask: bool = False,
) -> Dict[str, Any]:
    """Count black pixels in a BGR screen-capture frame.

    Replicates the logic of ``count_black_pixels`` but returns a
    plain dict so the result is cheap to pickle across the process
    boundary.  When ``return_mask`` is True the mask is encoded as a
    base-64 PNG byte-string to keep serialisation compact.

    Parameters
    ----------
    frame_bgr : np.ndarray
        Raw BGR screenshot (H×W×3, uint8).
    black_color_threshold : int
        Grayscale value below which a pixel counts as "black" (0-255).
    return_mask : bool
        If True, include a ``mask_bgr`` key with the black-pixel mask.

    Returns
    -------
    dict
        Keys: ``black_count``, ``total_pixels``, ``black_ratio``,
        and optionally ``mask_bgr`` (ndarray).
    """
    try:
        if frame_bgr is None:
            return _empty(return_mask)

        if len(frame_bgr.shape) == 3:
            gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        else:
            gray = frame_bgr

        total_pixels = int(gray.size)
        _, mask = cv2.threshold(
            gray, black_color_threshold, 255, cv2.THRESH_BINARY_INV
        )
        black_count = int(np.sum(mask > 0))
        ratio = (
            (black_count / total_pixels) * 100.0 if total_pixels > 0 else 0.0
        )

        result: Dict[str, Any] = {
            "black_count": black_count,
            "total_pixels": total_pixels,
            "black_ratio": round(ratio, 2),
        }

        if return_mask:
            result["mask_bgr"] = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)

        return result

    except Exception as exc:
        result = _empty(return_mask)
        result["error"] = str(exc)
        return result


def _empty(return_mask: bool) -> Dict[str, Any]:
    """Return a zero-result dict matching the success shape."""
    result: Dict[str, Any] = {
        "black_count": 0,
        "total_pixels": 0,
        "black_ratio": 0.0,
    }
    if return_mask:
        result["mask_bgr"] = None
    return result
