"""
Shared shell hook singleton.

Consolidates RegisterShellHookWindow into a single call using one hidden
Qt window as the hook recipient. All per-window message pump processors
subscribe to this single native event filter instead of each window
installing its own.

This avoids N redundant shell hook registrations and N redundant native
event filters when there are N replica windows.
"""

import ctypes
import threading
from typing import List, Optional

from PyQt5.QtCore import QAbstractNativeEventFilter, QByteArray, Qt
from PyQt5.QtWidgets import QWidget, QApplication

from .native.message import MSG
from .native.hook import register_shell_hook_window, deregister_shell_hook_window


class SharedShellHook(QAbstractNativeEventFilter):
    """
    Singleton native event filter that receives shell hook messages for
    ALL replica windows via a single RegisterShellHookWindow call.

    Processors (WindowKeeper, HotKeyManager, GroupSwitchManager,
    FlashCloner) register themselves here instead of each
    MessagePumpManager installing its own native event filter.

    Usage::

        hook = SharedShellHook()
        hook.initialize()
        hook.register_processor(my_processor)
        ...
        hook.unregister_processor(my_processor)
        hook.dispose()
    """

    _instance: Optional["SharedShellHook"] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls) -> "SharedShellHook":
        # Double-checked locking for thread-safe singleton
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    obj = super().__new__(cls)
                    obj._hook_widget = None
                    obj._processors: List = []
                    obj._processors_lock = threading.Lock()
                    obj._initialized = False
                    cls._instance = obj
        return cls._instance

    # ── lifecycle ─────────────────────────────────────────────────

    def initialize(self) -> None:
        """
        Create the hidden hook host window, register it as a shell hook
        recipient, and install this object as a native event filter on
        the shared QApplication.  Idempotent.
        """
        if self._initialized:
            return

        # Create a hidden widget whose HWND receives WM_SHELLHOOK messages
        self._hook_widget = QWidget()
        self._hook_widget.setWindowTitle("EVE-Aura Shell Hook Host")
        self._hook_widget.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._hook_widget.resize(1, 1)
        self._hook_widget.show()
        self._hook_widget.hide()

        hwnd = int(self._hook_widget.winId())
        if not register_shell_hook_window(hwnd):
            print("[WARNING] SharedShellHook: RegisterShellHookWindow failed")

        # Install as QApplication-level native event filter
        app = QApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self)
        else:
            print("[WARNING] SharedShellHook: no QApplication instance available")

        self._initialized = True

    def dispose(self) -> None:
        """
        Deregister the shell hook, remove the native event filter,
        destroy the hidden widget, and clear all processor registrations.
        Safe to call multiple times.
        """
        if not self._initialized:
            return

        # Remove native event filter
        app = QApplication.instance()
        if app is not None:
            app.removeNativeEventFilter(self)

        # Deregister shell hook
        if self._hook_widget is not None:
            try:
                hwnd = int(self._hook_widget.winId())
                deregister_shell_hook_window(hwnd)
            except Exception:
                pass
            self._hook_widget.close()
            self._hook_widget = None

        # Clear all processors
        with self._processors_lock:
            self._processors.clear()

        self._initialized = False

    # ── processor registration ────────────────────────────────────

    def register_processor(self, processor) -> None:
        """
        Register a MessagePumpProcessor to receive shell hook / hotkey
        messages dispatched by this filter.

        ``processor`` must expose ``process(msg: int, wparam: int,
        lparam: int) -> bool`` and ``dispose()`` methods (duck-typed to
        avoid a circular import with ``message_pump.py``).
        """
        with self._processors_lock:
            if processor not in self._processors:
                self._processors.append(processor)

    def unregister_processor(self, processor) -> None:
        """Remove a previously registered processor."""
        with self._processors_lock:
            if processor in self._processors:
                self._processors.remove(processor)

    # ── QAbstractNativeEventFilter ─────────────────────────────────

    def nativeEventFilter(self, event_type: QByteArray, message: int):
        """
        Received for every native Windows message posted to *any* Qt
        window's event queue.  We forward only WM_SHELLHOOK and
        WM_HOTKEY to registered processors.
        """
        try:
            msg = ctypes.cast(
                ctypes.c_void_p(int(message)),
                ctypes.POINTER(MSG)
            ).contents

            # Only process shell hook and hotkey messages
            from .native.message import WM_SHELLHOOK, WM_HOTKEY
            if msg.message not in (WM_SHELLHOOK, WM_HOTKEY):
                return False, 0

            with self._processors_lock:
                processors_snapshot = self._processors.copy()

            for processor in processors_snapshot:
                try:
                    if processor.process(msg.message, msg.wParam, msg.lParam):
                        return True, 0
                except Exception:
                    continue
        except Exception:
            pass

        return False, 0
