"""
Shared services for the locate_window module.

Provides two singletons:

- **WindowCacheService** — runs EnumWindows on a background daemon thread
  so that the GUI thread never blocks on window enumeration.  Results are
  cached and refreshed every 1.5 seconds.  All WindowListMenuManager instances
  read from this cache instead of calling EnumWindows synchronously.

- **ReplicaWindowRegistry** — thread-safe collection of all active
  MainWindow instances.  Replaces the old single ``_main_window`` attribute.
"""

import threading
import time
from typing import List, Optional

# Avoid top-level PyQt5 imports so module.py can control when Qt
# is initialised.  The cache-service thread imports TaskWindowSeeker
# lazily inside its refresh loop.


class WindowCacheService:
    """
    Singleton background cache for EnumWindows results.

    The daemon thread calls ``TaskWindowSeeker._find_windows()`` every
    ``REFRESH_INTERVAL`` seconds and stores the resulting list.  GUI
    consumers call ``get_windows()`` (O(1) snapshot) instead of blocking
    on EnumWindows themselves.
    """

    REFRESH_INTERVAL = 1.5  # seconds

    _instance: Optional["WindowCacheService"] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls) -> "WindowCacheService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    obj = super().__new__(cls)
                    obj._cache: List = []
                    obj._data_lock = threading.Lock()
                    obj._owner_hwnd = 0
                    obj._running = False
                    obj._thread: Optional[threading.Thread] = None
                    obj._seeker = None  # lazy init
                    obj._seeker_owner = 0
                    cls._instance = obj
        return cls._instance

    # ── lifecycle ─────────────────────────────────────────────────

    def initialize(self, owner_hwnd: int = 0) -> None:
        """Set the owner HWND so the seeker can skip our own windows."""
        self._owner_hwnd = owner_hwnd

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        """Launch the background refresh thread (idempotent)."""
        if self._running:
            return
        self._running = True
        # An Event is used as the sleep primitive: stop() can set/clear
        # it to interrupt the wait instantly rather than polling every
        # 100 ms. It defaults to set so the wait() returns False after
        # the interval and the loop iterates.
        self._wake_event = threading.Event()
        self._wake_event.set()
        self._thread = threading.Thread(
            target=self._refresh_loop,
            daemon=True,
            name="window-cache",
        )
        self._thread.start()

    def stop(self) -> None:
        """
        Signal the background thread to exit and wait for it to join.
        Safe to call multiple times.
        """
        if not self._running:
            return
        self._running = False
        # Interrupt any in-flight wait so shutdown is prompt.
        wake = getattr(self, "_wake_event", None)
        if wake is not None:
            wake.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None

    # ── data access ───────────────────────────────────────────────

    def get_windows(self) -> List:
        """Return a shallow copy of the current cached window list."""
        with self._data_lock:
            return list(self._cache)

    def invalidate(self) -> None:
        """Clear the cache so the next read forces a refresh."""
        with self._data_lock:
            self._cache = []

    # ── background thread ─────────────────────────────────────────

    def _refresh_loop(self) -> None:
        """Continuously refresh the window list on a daemon thread."""
        wake = getattr(self, "_wake_event", None)
        while self._running:
            try:
                self._do_refresh()
            except Exception:
                pass  # keep stale cache on transient errors
            # Single timed wait instead of a 0.1 s busy-poll. The event
            # is set during normal operation, so wait() returns False
            # after the interval elapses and the loop iterates. stop()
            # sets it to interrupt the wait immediately on shutdown.
            if wake is not None:
                wake.clear()
                wake.wait(timeout=self.REFRESH_INTERVAL)
            else:
                deadline = time.time() + self.REFRESH_INTERVAL
                while self._running and time.time() < deadline:
                    time.sleep(0.1)

    def _do_refresh(self) -> None:
        """Enumerate all task-windows and update the cache."""
        from .window_seekers import TaskWindowSeeker

        # Reuse the seeker instance, re-creating only if owner changed
        if self._seeker is None or self._seeker_owner != self._owner_hwnd:
            self._seeker = TaskWindowSeeker()
            self._seeker.owner_handle = self._owner_hwnd
            self._seeker.skip_not_visible = True
            self._seeker_owner = self._owner_hwnd

        try:
            windows = self._seeker._find_windows()
            with self._data_lock:
                self._cache = windows
        except Exception:
            # If EnumWindows fails, keep whatever was in the cache before
            pass


class ReplicaWindowRegistry:
    """
    Singleton collection of all active MainWindow instances.

    Thread-safe for use from both the module lifecycle (Tk main thread)
    and Qt widget event handlers (same thread in practice, but the lock
    provides correctness guarantees).
    """

    _instance: Optional["ReplicaWindowRegistry"] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls) -> "ReplicaWindowRegistry":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    obj = super().__new__(cls)
                    obj._windows: List = []
                    obj._windows_lock = threading.Lock()
                    cls._instance = obj
        return cls._instance

    # ── properties ────────────────────────────────────────────────

    @property
    def windows(self) -> List:
        """Return a snapshot of all active windows."""
        with self._windows_lock:
            return list(self._windows)

    @property
    def count(self) -> int:
        """Number of active replica windows."""
        with self._windows_lock:
            return len(self._windows)

    # ── mutation ──────────────────────────────────────────────────

    def add(self, window) -> None:
        """Register a new MainWindow."""
        with self._windows_lock:
            self._windows.append(window)

    def remove(self, window) -> None:
        """Unregister a MainWindow (called from its closeEvent)."""
        with self._windows_lock:
            if window in self._windows:
                self._windows.remove(window)

    def close_all(self) -> None:
        """
        Close every registered window.  Each window's ``closeEvent`` will
        call ``remove()``, so we iterate a snapshot.
        """
        for window in self.windows:
            try:
                window.close()
            except Exception:
                pass
