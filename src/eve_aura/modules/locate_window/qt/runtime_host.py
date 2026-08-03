"""Qt runtime lifecycle hosted safely inside the Tk application."""

from __future__ import annotations

import sys
import time
from typing import Any, Callable, Optional


class QtRuntimeHost:
    """Own QApplication integration, event pumping, and native shared services."""

    def __init__(
        self,
        tk_root: Any,
        log: Any,
        *,
        qt_app_factory: Optional[Callable[[], Any]] = None,
        shared_start: Optional[Callable[[], None]] = None,
        shared_stop: Optional[Callable[[], None]] = None,
        windows_close: Optional[Callable[[], None]] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._tk_root = tk_root
        self._log = log
        self._qt_app_factory = qt_app_factory or self._create_qt_app
        self._shared_start = shared_start or self._start_default_shared_services
        self._shared_stop = shared_stop or self._stop_default_shared_services
        self._windows_close = windows_close or self._close_default_windows
        self._clock = clock
        self._qt_app = None
        self._pump_after_id: Optional[str] = None
        self._message_pumps: list[Any] = []
        self._shared_initialized = False
        self._closed = False

    @property
    def qt_app(self) -> Any:
        return self._qt_app

    @property
    def pump_running(self) -> bool:
        return self._pump_after_id is not None

    def ensure_initialized(self) -> Any:
        """Create or reuse QApplication exactly once."""
        if self._closed:
            raise RuntimeError("Qt runtime is already closed")
        if self._qt_app is None:
            self._qt_app = self._qt_app_factory()
            self._qt_app.setApplicationName("EVE-Aura")
            self._qt_app.setStyle("Fusion")
            self._log.info(
                "QApplication initialized (Qt event pump deferred until needed)"
            )
        return self._qt_app

    def ensure_shared_initialized(self) -> None:
        """Start native hook and window cache once."""
        if self._closed:
            raise RuntimeError("Qt runtime is already closed")
        if self._shared_initialized:
            return
        self._shared_start()
        self._shared_initialized = True
        self._log.info("Shared services initialized (shell hook + window cache)")

    def start_pump(self) -> None:
        """Start the adaptive Tk-driven Qt event pump once."""
        self.ensure_initialized()
        if self._pump_after_id is None:
            self._pump_events()

    def stop_pump(self) -> None:
        """Cancel the scheduled Qt event callback if present."""
        callback_id = self._pump_after_id
        self._pump_after_id = None
        if callback_id is None:
            return
        try:
            self._tk_root.after_cancel(callback_id)
        except Exception:
            self._log.exception("Failed to cancel Qt event pump")

    def register_message_pump(self, message_pump: Any) -> None:
        """Transfer ownership of a per-window message pump to this host."""
        if self._closed:
            raise RuntimeError("Qt runtime is already closed")
        self._message_pumps.append(message_pump)

    def shutdown(self) -> None:
        """Idempotently release Qt callbacks and native shared resources."""
        if self._closed:
            return
        self._closed = True
        self.stop_pump()

        for message_pump in reversed(self._message_pumps):
            try:
                message_pump.dispose()
            except Exception:
                self._log.exception("Failed to dispose window message pump")
        self._message_pumps.clear()

        try:
            self._windows_close()
        except Exception:
            self._log.exception("Failed to close Qt replica windows")

        if self._shared_initialized:
            try:
                self._shared_stop()
            except Exception:
                self._log.exception("Failed to stop Qt shared services")
            self._shared_initialized = False

    def _pump_events(self) -> None:
        if self._closed:
            return
        delay = 80
        if self._qt_app is not None:
            started = self._clock()
            try:
                self._qt_app.processEvents()
                if self._clock() - started > 0.03:
                    delay = 200
            except Exception:
                delay = 200
                self._log.exception("Qt event processing failed")
        self._pump_after_id = self._tk_root.after(delay, self._pump_events)

    @staticmethod
    def _create_qt_app() -> Any:
        from PyQt5.QtWidgets import QApplication

        return QApplication.instance() or QApplication(sys.argv)

    @staticmethod
    def _start_default_shared_services() -> None:
        from ..shared_services import WindowCacheService
        from ..shared_shell_hook import SharedShellHook

        hook = SharedShellHook()
        cache = WindowCacheService()
        try:
            hook.initialize()
            cache.initialize(owner_hwnd=0)
            cache.start()
        except Exception:
            try:
                cache.stop()
            finally:
                hook.dispose()
            raise

    @staticmethod
    def _stop_default_shared_services() -> None:
        from ..shared_services import WindowCacheService
        from ..shared_shell_hook import SharedShellHook

        WindowCacheService().stop()
        SharedShellHook().dispose()

    @staticmethod
    def _close_default_windows() -> None:
        from ..shared_services import ReplicaWindowRegistry

        for window in ReplicaWindowRegistry().windows:
            try:
                window.close()
            except Exception:
                pass
