"""Transactional construction of Locate Window replica windows."""

from __future__ import annotations

from typing import Callable, Optional


class ReplicaWindowFactory:
    """Build, wire and register one replica window as a single operation."""

    def __init__(
        self,
        runtime,
        *,
        window_class=None,
        menu_manager_class=None,
        message_pump_class=None,
        registry=None,
        cache_service=None,
    ) -> None:
        self._runtime = runtime
        self._window_class = window_class
        self._menu_manager_class = menu_manager_class
        self._message_pump_class = message_pump_class
        self._registry = registry
        self._cache_service = cache_service

    @property
    def active_count(self) -> int:
        self._resolve_dependencies()
        return self._registry.count

    def create(
        self,
        *,
        use_hotkeys: bool,
        configure: Optional[Callable[[object], None]] = None,
    ):
        """Create a window, rolling back all partial resources on failure."""
        self._resolve_dependencies()
        self._runtime.ensure_shared_initialized()
        self._runtime.start_pump()

        window = None
        message_pump = None
        registered = False
        try:
            window = self._window_class(use_hotkeys=use_hotkeys)
            menu_manager = self._menu_manager_class(window)
            menu_manager.set_cache_service(self._cache_service)
            window._window_list_manager = menu_manager

            message_pump = self._message_pump_class(
                window,
                enable_hotkeys=use_hotkeys,
            )
            message_pump.initialize()
            if configure is not None:
                configure(window)
            window.show()
            self._registry.add(window)
            registered = True
            self._runtime.register_message_pump(message_pump)
            return window
        except Exception:
            if registered and window is not None:
                self._registry.remove(window)
            if message_pump is not None:
                try:
                    message_pump.dispose()
                except Exception:
                    pass
            if window is not None:
                try:
                    window.close()
                except Exception:
                    pass
            raise

    def _resolve_dependencies(self) -> None:
        if self._window_class is None:
            from .qt.main_window import MainWindow

            self._window_class = MainWindow
        if self._menu_manager_class is None:
            from .qt.window_list_menu import WindowListMenuManager

            self._menu_manager_class = WindowListMenuManager
        if self._message_pump_class is None:
            from .message_pump import MessagePumpManager

            self._message_pump_class = MessagePumpManager
        if self._registry is None or self._cache_service is None:
            from .shared_services import ReplicaWindowRegistry, WindowCacheService

            if self._registry is None:
                self._registry = ReplicaWindowRegistry()
            if self._cache_service is None:
                self._cache_service = WindowCacheService()
