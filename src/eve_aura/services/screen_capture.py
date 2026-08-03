"""Thread-safe screen capture service for EVE-Aura."""

from __future__ import annotations

import logging
import threading
from typing import Optional, Tuple

import cv2
import numpy as np

try:
    import mss as _mss_lib

    _MSS_AVAILABLE = True
except Exception:
    _mss_lib = None
    _MSS_AVAILABLE = False


logger = logging.getLogger(__name__)


class ScreenCapture:
    """Capture screen regions as BGR arrays.

    MSS objects are created lazily and stored per calling thread. This avoids
    sharing native capture handles between Tk's UI thread and monitoring
    workers. Call :meth:`close_current_thread` when a long-running worker exits.
    """

    def __init__(self) -> None:
        self._thread_local = threading.local()
        self._closed = False
        self._state_lock = threading.Lock()

    @property
    def mss_available(self) -> bool:
        with self._state_lock:
            return _MSS_AVAILABLE and not self._closed

    @staticmethod
    def make_monitor(x: int, y: int, w: int, h: int) -> Optional[dict]:
        if w <= 0 or h <= 0:
            return None
        return {
            "left": int(x),
            "top": int(y),
            "width": int(w),
            "height": int(h),
        }

    def _get_thread_mss(self):
        with self._state_lock:
            if self._closed or not _MSS_AVAILABLE:
                return None
        if getattr(self._thread_local, "mss_failed", False):
            return None
        sct = getattr(self._thread_local, "sct", None)
        if sct is not None:
            return sct
        try:
            sct = _mss_lib.mss()
            self._thread_local.sct = sct
            return sct
        except Exception:
            self._thread_local.mss_failed = True
            logger.debug("MSS initialization failed; using pyautogui", exc_info=True)
            return None

    def _disable_thread_mss(self) -> None:
        """Discard a failed handle and keep this thread on the fallback path."""
        sct = getattr(self._thread_local, "sct", None)
        if sct is not None and hasattr(sct, "close"):
            try:
                sct.close()
            except Exception:
                logger.debug("Failed to close broken MSS handle", exc_info=True)
        self._thread_local.sct = None
        self._thread_local.mss_failed = True

    def grab(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        *,
        prebuilt_monitor: Optional[dict] = None,
    ) -> Optional[np.ndarray]:
        """Capture a region and return a BGR ndarray, or ``None`` on failure."""
        monitor = prebuilt_monitor or self.make_monitor(x, y, w, h)
        if monitor is None:
            return None
        with self._state_lock:
            if self._closed:
                return None

        sct = self._get_thread_mss()
        if sct is not None:
            try:
                image = np.asarray(sct.grab(monitor))
                if image.ndim == 3 and image.shape[2] >= 3:
                    return image[:, :, :3].copy()
            except Exception:
                logger.debug("MSS capture failed; using pyautogui", exc_info=True)
                self._disable_thread_mss()

        try:
            import pyautogui

            screenshot = pyautogui.screenshot(
                region=(
                    monitor["left"],
                    monitor["top"],
                    monitor["width"],
                    monitor["height"],
                )
            )
            return cv2.cvtColor(np.asarray(screenshot), cv2.COLOR_RGB2BGR)
        except Exception:
            logger.debug("Screen capture fallback failed", exc_info=True)
            return None

    def get_monitors(self) -> list[dict]:
        """Return physical monitor rectangles, or an empty list on failure."""
        sct = self._get_thread_mss()
        if sct is None:
            return []
        try:
            return [dict(monitor) for monitor in sct.monitors[1:]]
        except Exception:
            logger.debug("Failed to enumerate monitors", exc_info=True)
            return []

    def close_current_thread(self) -> None:
        """Release the MSS handle owned by the calling thread."""
        sct = getattr(self._thread_local, "sct", None)
        if sct is not None and hasattr(sct, "close"):
            try:
                sct.close()
            except Exception:
                logger.debug("Failed to close MSS handle", exc_info=True)
        self._thread_local.sct = None
        self._thread_local.mss_failed = False

    def close(self) -> None:
        """Prevent new captures and release the current thread's handle."""
        with self._state_lock:
            self._closed = True
        self.close_current_thread()


Region = Tuple[int, int, int, int]
