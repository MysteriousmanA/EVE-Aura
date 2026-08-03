"""Windows single-instance coordination for the full EVE Aura application."""

from __future__ import annotations

import ctypes
import logging
import os
from typing import Any


log = logging.getLogger("eve_aura.single_instance")

ERROR_ALREADY_EXISTS = 183
WAIT_OBJECT_0 = 0


class SingleInstanceGuard:
    """Own a named mutex and receive wake requests through a named event.

    The event is auto-reset. A second process signals it and exits; the primary
    process consumes the signal from its Tk event-loop polling callback.
    """

    MUTEX_NAME = r"Local\EVE_Aura_SingleInstance_Mutex"
    WAKE_EVENT_NAME = r"Local\EVE_Aura_SingleInstance_Wake"

    def __init__(self, *, platform: str | None = None, kernel32: Any = None) -> None:
        self._platform = os.name if platform is None else platform
        self._kernel32 = kernel32
        self._mutex_handle = 0
        self._event_handle = 0
        self._acquired = False

    def acquire(self) -> bool:
        """Return True for the primary instance and signal/return False otherwise."""
        if self._platform != "nt":
            self._acquired = True
            return True

        kernel32 = self._get_kernel32()
        try:
            self._event_handle = kernel32.CreateEventW(
                None, False, False, self.WAKE_EVENT_NAME
            )
            self._mutex_handle = kernel32.CreateMutexW(
                None, False, self.MUTEX_NAME
            )
            if not self._mutex_handle:
                log.warning("Could not create the single-instance mutex; continuing")
                self._close_handle("_event_handle")
                self._acquired = True
                return True

            if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
                if self._event_handle:
                    kernel32.SetEvent(self._event_handle)
                self.close()
                return False

            self._acquired = True
            return True
        except Exception:
            log.exception("Single-instance initialization failed; continuing")
            self.close()
            self._acquired = True
            return True

    def consume_wake_request(self) -> bool:
        """Consume one pending request from a secondary process."""
        if self._platform != "nt" or not self._event_handle:
            return False
        try:
            return self._get_kernel32().WaitForSingleObject(
                self._event_handle, 0
            ) == WAIT_OBJECT_0
        except Exception:
            log.exception("Failed to poll the single-instance wake event")
            return False

    def close(self) -> None:
        """Release owned handles. Windows also releases them on process exit."""
        self._close_handle("_mutex_handle")
        self._close_handle("_event_handle")
        self._acquired = False

    def _get_kernel32(self):
        if self._kernel32 is None:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateEventW.argtypes = [
                ctypes.c_void_p,
                ctypes.c_bool,
                ctypes.c_bool,
                ctypes.c_wchar_p,
            ]
            kernel32.CreateEventW.restype = ctypes.c_void_p
            kernel32.CreateMutexW.argtypes = [
                ctypes.c_void_p,
                ctypes.c_bool,
                ctypes.c_wchar_p,
            ]
            kernel32.CreateMutexW.restype = ctypes.c_void_p
            kernel32.SetEvent.argtypes = [ctypes.c_void_p]
            kernel32.SetEvent.restype = ctypes.c_bool
            kernel32.WaitForSingleObject.argtypes = [
                ctypes.c_void_p,
                ctypes.c_ulong,
            ]
            kernel32.WaitForSingleObject.restype = ctypes.c_ulong
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle.restype = ctypes.c_bool
            self._kernel32 = kernel32
        return self._kernel32

    def _close_handle(self, attribute: str) -> None:
        handle = getattr(self, attribute)
        if not handle:
            return
        try:
            self._get_kernel32().CloseHandle(handle)
        except Exception:
            log.exception("Failed to close a single-instance handle")
        finally:
            setattr(self, attribute, 0)

    def __enter__(self) -> "SingleInstanceGuard":
        return self

    def __exit__(self, _exc_type, _exc, _traceback) -> None:
        self.close()
