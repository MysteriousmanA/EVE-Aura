"""Pure subprocess entry points for rat-helper image processing."""

from __future__ import annotations

from typing import Any

import numpy as np
from multiprocessing.shared_memory import SharedMemory

from .digit_counter import count_digit_rows


def _open_shm_frame(
    shm_name: str,
    shape: tuple,
    dtype: np.dtype,
) -> np.ndarray:
    """Copy a shared-memory frame into worker-local memory."""
    shm = SharedMemory(name=shm_name)
    try:
        return np.ndarray(shape, dtype=dtype, buffer=shm.buf).copy()
    finally:
        try:
            shm.close()
        except Exception:
            pass


def detect_digit_rows_shm(
    shm_name: str,
    shape: tuple,
    dtype: np.dtype,
) -> dict[str, Any]:
    """Count numeric rows in a frame supplied through shared memory."""
    try:
        frame_bgr = _open_shm_frame(shm_name, shape, dtype)
        detection = count_digit_rows(frame_bgr)
        return {
            "valid": detection.valid,
            "count": detection.count,
            "boxes": [list(box) for box in detection.boxes],
            "polarity": detection.polarity,
            "texts": list(detection.texts),
            "scores": list(detection.scores),
            "error": detection.error,
        }
    except Exception as exc:
        return {
            "valid": False,
            "count": 0,
            "boxes": [],
            "polarity": "unknown",
            "error": str(exc),
        }
