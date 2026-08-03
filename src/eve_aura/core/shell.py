"""Application Shell — the framework-level window container.

The Shell owns:
- The Tk root window
- The sidebar (module list) and content area
- Shared services (Audio, Config, ScreenCapture, Log, EventBus)
- The ModuleHost integration point (hosting details live outside the shell)

Modules do NOT create their own Tk root — they receive a parent frame
from the Shell and build their UI inside it.
"""

from __future__ import annotations

import os
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Any, Callable, Optional

from eve_aura.core.app_services import AppServices
from eve_aura.core.events import Events
from eve_aura.core.module_host import ModuleHost
from eve_aura.core.design import (
    SUCCESS_GREEN, DANGER_RED, PRIMARY_BLUE,
)
from eve_aura.utils.fonts import scaled_font, scaled_dimension


class ApplicationShell:
    """The application shell — builds the main window and hosts modules."""

    # ── construction ───────────────────────────────────────────────

    def __init__(
        self,
        title: str = "EVE Aura",
        geometry: Optional[str] = None,
        cache_dir: Optional[str] = None,
        services: Optional[AppServices] = None,
    ):
        if services is not None and cache_dir is not None:
            raise ValueError("cache_dir cannot be combined with an AppServices instance")

        # -- Tk root --
        self.root = tk.Tk()

        self._base_font_size = 20
        self._applied_font_size = self._base_font_size
        self._default_font = tkfont.nametofont("TkDefaultFont")
        self._default_font.configure(family="Microsoft YaHei", size=self._base_font_size)

        self.root.title(title)

        # Compute responsive initial geometry (85 % of screen, capped).
        if geometry is None:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            w = min(1600, int(sw * 0.85))
            h = min(1140, int(sh * 0.85))
            geometry = f"{w}x{h}"
        self.root.geometry(geometry)

        # -- shared services (instantiated once, shared across modules) --
        if services is None:
            if cache_dir is None:
                cache_dir = self._resolve_cache_dir()
            services = AppServices.create(cache_dir)
        self._bind_services(services)

        # -- UI state --
        self._closing = False
        self._instance_wake_checker: Optional[Callable[[], bool]] = None

        # -- unified UI update throttles (prevent monitoring threads from
        #    flooding the Tk event loop with root.after(0, ...) callbacks
        #    and starving window-drag / resize events).
        #
        #    Three tiers:
        #      run_on_ui_thread     – critical (alerts, window show) → NO throttle
        #      schedule_display_update – canvas/image refreshes → ~10 FPS
        #      schedule_status_update  – label/text/log updates → ~5 FPS
        #      schedule_idle_update    – cosmetic (title, overlays) → idle priority
        # --
        self._last_ui_dispatch_ts = 0.0
        self._ui_dispatch_interval = 0.1  # display: max ~10 updates / sec
        self._last_status_dispatch_ts = 0.0
        self._status_dispatch_interval = 0.2  # status: max ~5 updates / sec
        self._ui_dispatch_lock = threading.Lock()

        # -- services that need special handling --
        self._tray_icon: Any = None
        self.window_icon: Any = None

        # -- dynamic global scaling --
        self._ref_geo = self._parse_geometry(geometry)
        self._resize_after_id: Optional[str] = None
        self._last_known_width: int = self._ref_geo[0]
        self._last_known_height: int = self._ref_geo[1]
        self._ttk_style: Optional[ttk.Style] = None

        # -- build UI --
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_shell_ui()
        self.module_host = ModuleHost(self, self._button_frame)
        self.registry = self.module_host.registry  # compatibility alias
        self._apply_window_icon()
        self.root.bind("<Configure>", self._on_root_configure)

    def _bind_services(self, services: AppServices) -> None:
        """Expose explicit services plus compatibility aliases for modules."""
        self.services = services
        self.event_bus = services.event_bus
        self.log_service = services.log_service
        self.log = services.log_service.get_logger("shell")
        self.config_manager = services.config_manager
        self.audio_service = services.audio_service
        self.screen_capture = services.screen_capture
        self.process_pool = services.process_pool

    # ── global scaling ──────────────────────────────────────────────

    @staticmethod
    def _parse_geometry(geo: str) -> tuple:
        w, h = geo.split("x")
        return (int(w), int(h))

    def _on_root_configure(self, event) -> None:
        """Debounced resize handler — defers scaling until the user pauses.

        Only triggers on actual size changes (not mere window moves), and
        uses a 150 ms debounce so the resize work doesn't fight the
        ongoing drag operation.
        """
        if event.widget is not self.root:
            return
        # Discard transient 0×0 events (minimize / restore transitions).
        if event.width < 10 or event.height < 10:
            return
        # Ignore position-only changes — window drag (move) doesn't need scaling.
        if event.width == self._last_known_width and event.height == self._last_known_height:
            return
        self._last_known_width = event.width
        self._last_known_height = event.height
        if self._resize_after_id:
            self.root.after_cancel(self._resize_after_id)
        self._resize_after_id = self.root.after(
            150, lambda w=event.width, h=event.height: self._apply_scaling(w, h)
        )

    def _apply_scaling(self, width: int, height: int) -> None:
        """Scale fonts, entry styles, and sidebar proportionally."""
        self._resize_after_id = None
        try:
            w_ratio = width / self._ref_geo[0]
            h_ratio = height / self._ref_geo[1]
            scale = max(0.8, min(1.8, min(w_ratio, h_ratio)))
            new_size = max(8, int(self._base_font_size * scale))
            if new_size == self._applied_font_size:
                return
            self._applied_font_size = new_size
            self._default_font.configure(size=new_size)

            # Re-apply Entry / Spinbox font so it tracks the new default size.
            self._configure_entry_style()

            # Scale sidebar width proportionally.
            sidebar_w = max(100, scaled_dimension(9.0))
            self.sidebar.configure(width=sidebar_w)
        except Exception:
            # Scaling is cosmetic — never let a font / style error crash the app.
            pass

    def _configure_entry_style(self) -> None:
        """Set TEntry / TSpinbox font & padding based on current scaling."""
        if self._ttk_style is None:
            self._ttk_style = ttk.Style()
        _font = scaled_font(1.2)
        self._ttk_style.configure("TEntry", font=_font, padding=(8, 4))
        self._ttk_style.configure("TSpinbox", font=_font, padding=(8, 4))

    # ── path helpers ────────────────────────────────────────────────

    def _resolve_cache_dir(self) -> str:
        """Find the cache directory."""
        # Use the src/eve_aura/cache/ folder (consistent with all other modules)
        candidates = []
        if getattr(sys, "frozen", False):
            candidates.append(os.path.join(os.path.dirname(sys.executable), "cache"))
        else:
            # src/eve_aura/core/shell.py -> src/eve_aura/cache/
            current = os.path.dirname(os.path.abspath(__file__))
            app_root = os.path.normpath(os.path.join(current, ".."))
            candidates.append(os.path.join(app_root, "cache"))
        for c in candidates:
            if os.path.isdir(c) or not os.path.exists(c):
                return c
        return os.path.join(os.getcwd(), "cache")

    def _resolve_asset_path(self, filename: str) -> Optional[str]:
        candidates = []
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, "assets", filename))
        if getattr(sys, "frozen", False):
            exe_dir = os.path.dirname(sys.executable)
            candidates.append(os.path.join(exe_dir, "assets", filename))
            candidates.append(os.path.join(exe_dir, "..", "assets", filename))
        # source run
        current = os.path.dirname(os.path.abspath(__file__))
        candidates.append(
            os.path.normpath(os.path.join(current, "..", "assets", filename))
        )
        seen = set()
        for p in candidates:
            np = os.path.normpath(p)
            if np in seen:
                continue
            seen.add(np)
            if os.path.exists(np):
                return np
        return None

    def _apply_window_icon(self) -> None:
        path = self._resolve_asset_path("taskbar_icon.png")
        if not path:
            return
        try:
            self.window_icon = tk.PhotoImage(file=path)
            self.root.iconphoto(True, self.window_icon)
        except Exception:
            pass

    # ── shell UI ────────────────────────────────────────────────────

    def _build_shell_ui(self) -> None:
        """Build the sidebar + content container with a draggable divider."""
        style = ttk.Style()
        style.configure("Green.TButton", foreground=SUCCESS_GREEN)
        style.configure("Red.TButton", foreground=DANGER_RED)
        style.configure("Blue.TButton", foreground=PRIMARY_BLUE)

        # Entry / Spinbox font — delegates to helper so it can be re-applied on resize.
        self._configure_entry_style()

        # PanedWindow lets the user drag the divider to resize the sidebar.
        self._paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self._paned.pack(fill=tk.BOTH, expand=True)

        # Sidebar — contains a vertical PanedWindow so the user can drag
        # the divider between the button area and the empty space below.
        self.sidebar = ttk.Frame(self._paned, width=scaled_dimension(9.0))
        self.sidebar.pack_propagate(False)

        ttk.Label(self.sidebar, text="功能模块", font=scaled_font(1.1, bold=True)).pack(
            anchor="w", padx=8, pady=(6, 4)
        )

        # Inner PanedWindow (vertical) — draggable divider between buttons & spacer.
        self._inner_paned = ttk.PanedWindow(self.sidebar, orient=tk.VERTICAL)
        self._inner_paned.pack(fill=tk.BOTH, expand=True, padx=4, pady=(2, 6))

        # Top pane: module buttons
        self._button_frame = ttk.Frame(self._inner_paned)
        self._inner_paned.add(self._button_frame, weight=2)

        # Bottom pane: empty spacer
        _spacer = ttk.Frame(self._inner_paned)
        self._inner_paned.add(_spacer, weight=1)

        # Force-quit button — pinned at the bottom of the sidebar.
        self._quit_btn = tk.Button(
            self.sidebar,
            text="强制退出",
            command=self.request_shutdown,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            cursor="hand2",
            anchor="center",
            fg=DANGER_RED,
            activeforeground=DANGER_RED,
            font=scaled_font(0.9),
        )
        self._quit_btn.pack(side=tk.BOTTOM, fill=tk.X, padx=4, pady=(0, 4))

        # Content area
        self.content = ttk.Frame(self._paned)

        # Add to paned window — sidebar first (fixed initial width), content expands.
        self._paned.add(self.sidebar, weight=0)
        self._paned.add(self.content, weight=1)

    # ── module management ───────────────────────────────────────────

    def load_modules(self, *module_classes: Any) -> None:
        """Compatibility proxy to the module host."""
        self.module_host.load_modules(*module_classes)

    def switch_module(self, module_id: str) -> bool:
        """Compatibility proxy to the module host."""
        return self.module_host.switch_module(module_id)

    # ── lifecycle ───────────────────────────────────────────────────

    def run(self) -> None:
        """Start the Tk mainloop. Blocks until window is closed."""
        self.event_bus.publish(Events.APP_STARTING)
        self.root.mainloop()

    def install_instance_wake_checker(
        self,
        checker: Callable[[], bool],
    ) -> None:
        """Poll a process-level signal and restore this window when requested."""
        self._instance_wake_checker = checker
        self.root.after(200, self._poll_instance_wake)

    def _poll_instance_wake(self) -> None:
        if self._closing or self._instance_wake_checker is None:
            return
        if self._instance_wake_checker():
            self._restore_main_window()
        self.root.after(200, self._poll_instance_wake)

    def _restore_main_window(self) -> None:
        """Restore and foreground the main window after a duplicate launch."""
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.focus_force()
        self.root.after(100, self.root.attributes, "-topmost", False)

    def request_shutdown(self, force: bool = False) -> None:
        """Signal all modules to shut down, then destroy the window.

        ``force`` is retained for API compatibility.  It does not bypass the
        re-entrancy guard because repeating module hooks can corrupt resources.
        """
        if self._closing:
            return
        self._closing = True

        self.log.info("Shutting down...")
        self._run_shutdown_step(
            "publish app-closing event",
            lambda: self.event_bus.publish(Events.APP_CLOSING),
        )

        # Flush any pending debounced config writes before modules shut down.
        self._run_shutdown_step("flush configuration", self.config_manager.flush)

        # Release dependants in reverse installation order.
        self._run_shutdown_step("shut down modules", self.module_host.shutdown_modules)

        self._run_shutdown_step("close screen capture", self.screen_capture.close)
        self._run_shutdown_step("shut down audio", self.audio_service.shutdown)
        self._run_shutdown_step(
            "shut down process pool",
            lambda: self.process_pool.shutdown(wait=False),
        )

        if self._tray_icon:
            self._run_shutdown_step("stop tray icon", self._tray_icon.stop)
            self._tray_icon = None

        self._run_shutdown_step("destroy root window", self.root.destroy)

    def _run_shutdown_step(self, name: str, callback: Callable[[], Any]) -> None:
        """Run one shutdown operation without blocking later cleanup steps."""
        try:
            callback()
        except Exception:
            self.log.exception("Failed to %s", name)

    def _on_close(self) -> None:
        """Handle WM_DELETE_WINDOW."""
        self.request_shutdown()

    def _schedule_throttled(
        self,
        func: Callable[..., Any],
        args: tuple,
        last_ts_attr: str,
        interval_attr: str,
    ) -> bool:
        """Common throttled dispatch used by display/status update helpers."""
        now = time.monotonic()
        with self._ui_dispatch_lock:
            if now - getattr(self, last_ts_attr) < getattr(self, interval_attr):
                return False
            setattr(self, last_ts_attr, now)
        self.root.after(0, func, *args)
        return True

    def schedule_display_update(self, func: Callable[..., Any], *args: Any) -> bool:
        """Schedule a display update on the UI thread, rate-limited globally.

        Multiple monitoring threads may call this concurrently; only one
        update is dispatched per ``_ui_dispatch_interval`` seconds (default
        100 ms ≈ 10 FPS).  Returns True if the update was scheduled.

        Use this for canvas / image refreshes.
        """
        return self._schedule_throttled(
            func, args,
            last_ts_attr="_last_ui_dispatch_ts",
            interval_attr="_ui_dispatch_interval",
        )

    def schedule_status_update(self, func: Callable[..., Any], *args: Any) -> bool:
        """Schedule a status / label / log-text update, rate-limited globally.

        Separate interval from ``schedule_display_update`` so that status
        text (which changes on every detection cycle) doesn't compete with
        canvas refreshes.  Default interval 200 ms ≈ 5 FPS.

        Returns True if the update was scheduled.
        """
        return self._schedule_throttled(
            func, args,
            last_ts_attr="_last_status_dispatch_ts",
            interval_attr="_status_dispatch_interval",
        )

    def schedule_idle_update(self, func: Callable[..., Any], *args: Any) -> None:
        """Schedule a low-priority cosmetic update via ``after_idle``.

        The callback runs ONLY when the Tk event queue has no pending
        events — it never competes with window-drag, resize, or button
        clicks.  Use for title-bar flashing, overlay show/hide, and
        other visual flourishes that can wait.
        """
        self.root.after_idle(func, *args)
