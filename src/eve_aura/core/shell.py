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
import re
import sys
import threading
import time
import tkinter as tk
import ctypes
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

        self._configure_windows_app_id()

        # -- Tk root --
        self.root = tk.Tk()

        self._base_font_size = 20
        self._applied_font_size = self._base_font_size
        self._default_font = tkfont.nametofont("TkDefaultFont")
        self._default_font.configure(family="Microsoft YaHei", size=self._base_font_size)

        self.root.title(title)

        # An explicit geometry passed by the caller takes precedence over
        # any persisted value — callers (e.g. tests) want deterministic size.
        self._explicit_geometry = geometry is not None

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

        # Restore the last-used window geometry when the caller didn't
        # pass an explicit one and the saved placement is still on a
        # visible screen (handles multi-monitor / disconnected displays).
        if not self._explicit_geometry:
            persisted = self._load_window_geometry()
            if persisted is not None:
                geometry = persisted
                self.root.geometry(geometry)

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

    def _parse_geometry(self, geo: str) -> tuple:
        """Parse ``WxH[+X+Y]`` into ``(w, h)`` for the scaling baseline."""
        rect = self._geometry_rect(geo)
        if rect is not None:
            return (rect[0], rect[1])
        m = self._WH_PREFIX_RE.match(geo.strip())
        if m is not None:
            return (int(m.group(1)), int(m.group(2)))
        w, h = geo.split("x")
        return (int(w), int(h))

    # ── window geometry persistence ────────────────────────────────

    _GEOMETRY_NAMESPACE = "shell"
    _GEOMETRY_KEY = "window_geometry"
    # Absolute placement form: "WxH+X+Y" where X/Y may be negative (e.g. a
    # window parked on a monitor to the left of the primary). Tk's
    # "WxH-X-Y" form means *right/bottom-anchored offset* and is NOT an
    # absolute coordinate, so we never use it for storage.
    _GEOMETRY_RE = re.compile(r"^(\d+)x(\d+)\+(-?\d+)\+(-?\d+)$")
    # Matches the WxH prefix at the start of any geometry string
    # (bare "WxH" default, absolute "WxH+X+Y", or Tk's anchored "WxH-X-Y").
    _WH_PREFIX_RE = re.compile(r"^(\d+)x(\d+)")
    _SM_XVIRTUALSCREEN = 76
    _SM_YVIRTUALSCREEN = 77
    _SM_CXVIRTUALSCREEN = 78
    _SM_CYVIRTUALSCREEN = 79

    def _load_window_geometry(self) -> Optional[str]:
        """Return a persisted absolute geometry string, or None if invalid.

        Verifies the saved window rectangle overlaps a visible screen so a
        previously-attached (now disconnected) monitor doesn't strand the
        window off-screen.
        """
        try:
            data = self.config_manager.all(self._GEOMETRY_NAMESPACE)
        except Exception:
            return None
        geo = data.get(self._GEOMETRY_KEY) if isinstance(data, dict) else None
        if not isinstance(geo, str) or not geo:
            return None
        rect = self._geometry_rect(geo)
        if rect is None:
            return None
        w, h, _x, _y = rect
        if w < 200 or h < 150:
            return None
        if not self._is_rect_on_screen(rect):
            return None
        return geo

    def _save_window_geometry(self) -> None:
        """Persist the current window geometry in absolute coordinates.

        We read the size from ``wm geometry`` (content size, no drift) and
        the position from ``winfo_x/winfo_y`` (real screen pixels). The
        stored form is always ``WxH+X+Y`` with literal ``+`` separators so
        negative coordinates on a left-side monitor survive a restart —
        Tk's ``WxH-X-Y`` notation would otherwise mean "anchored to the
        right/bottom edge" and place the window elsewhere.
        """
        try:
            raw = self.root.geometry()
            x = self.root.winfo_x()
            y = self.root.winfo_y()
        except Exception:
            return
        size = self._WH_PREFIX_RE.match(raw)
        if size is None:
            return
        w, h = int(size.group(1)), int(size.group(2))
        # Don't persist minimized / implausible sizes.
        if w < 200 or h < 150:
            return
        # Skip iconic windows — their reported coordinates are unreliable.
        try:
            if self.root.state() == "iconic":
                return
        except Exception:
            pass
        abs_geo = f"{w}x{h}+{x}+{y}"
        rect = (w, h, x, y)
        if not self._is_rect_on_screen(rect):
            return
        try:
            self.config_manager.set(
                self._GEOMETRY_NAMESPACE, self._GEOMETRY_KEY, abs_geo
            )
        except Exception:
            self.log.exception("Failed to persist window geometry")

    @staticmethod
    def _geometry_rect(geo: str) -> Optional[tuple]:
        """Parse the absolute form ``WxH+X+Y`` into ``(w, h, x, y)``."""
        m = ApplicationShell._GEOMETRY_RE.match(geo.strip())
        if m is None:
            return None
        return (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)))

    def _virtual_screen_rect(self) -> Optional[tuple]:
        """Return ``(x1, y1, x2, y2)`` of the Windows virtual desktop.

        Covers all monitors. Returns None off-Windows or on failure so the
        caller can fall back to a permissive check.
        """
        if os.name != "nt":
            return None
        try:
            user32 = ctypes.windll.user32
            x = user32.GetSystemMetrics(self._SM_XVIRTUALSCREEN)
            y = user32.GetSystemMetrics(self._SM_YVIRTUALSCREEN)
            w = user32.GetSystemMetrics(self._SM_CXVIRTUALSCREEN)
            h = user32.GetSystemMetrics(self._SM_CYVIRTUALSCREEN)
        except Exception:
            return None
        if w <= 0 or h <= 0:
            return None
        return (x, y, x + w, y + h)

    def _is_rect_on_screen(self, rect: tuple) -> bool:
        """True when ``rect`` overlaps a visible (virtual) screen.

        Falls back to the Tk root's primary screen when the virtual-screen
        query is unavailable, and to ``True`` (permissive) when neither is
        usable.
        """
        w, h, x, y = rect
        virtual = self._virtual_screen_rect()
        if virtual is None:
            # Fallback: consider the Tk primary screen only.
            try:
                sw = self.root.winfo_screenwidth()
                sh = self.root.winfo_screenheight()
            except Exception:
                return True
            virtual = (0, 0, sw, sh)
        vx1, vy1, vx2, vy2 = virtual
        # Keep a small margin so windows parked at the very edge still count.
        margin = 32
        return not (
            x + w <= vx1 + margin
            or x >= vx2 - margin
            or y + h <= vy1 + margin
            or y >= vy2 - margin
        )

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

    def _configure_windows_app_id(self) -> None:
        """Register a stable Windows taskbar identity before creating Tk."""
        if os.name != "nt":
            return
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "EVEAura.Shell"
            )
        except Exception:
            pass

    def _apply_window_icon(self) -> None:
        try:
            if os.name == "nt":
                ico_path = self._resolve_asset_path("taskbar_icon.ico")
                if ico_path:
                    self.root.iconbitmap(default=ico_path)
            png_path = self._resolve_asset_path("taskbar_icon.png")
            if png_path:
                self.window_icon = tk.PhotoImage(file=png_path)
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

        # Force-quit button — pinned at the bottom of the sidebar. It is
        # packed BEFORE the expandable middle pane so the pack manager
        # reserves its space first; the middle pane only fills whatever is
        # left. This keeps the button fully visible at any window height.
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

        # Scrollable button area — canvas + scrollbar so users can scroll
        # when the module list is taller than the available sidebar height.
        self._scroll_container = ttk.Frame(self.sidebar)
        self._scroll_container.pack(fill=tk.BOTH, expand=True, padx=4, pady=(2, 6))

        self._sidebar_canvas = tk.Canvas(
            self._scroll_container,
            highlightthickness=0,
            borderwidth=0,
        )
        self._sidebar_scrollbar = ttk.Scrollbar(
            self._scroll_container,
            orient=tk.VERTICAL,
            command=self._sidebar_canvas.yview,
        )
        self._sidebar_canvas.configure(yscrollcommand=self._sidebar_scrollbar.set)

        self._sidebar_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._sidebar_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Inner frame that lives on the canvas — ModuleHost packs buttons here.
        self._button_frame = ttk.Frame(self._sidebar_canvas)
        self._button_frame_window = self._sidebar_canvas.create_window(
            (0, 0), window=self._button_frame, anchor="nw", tags="btn_frame"
        )

        # Keep scroll-region in sync with button count / reorder.
        self._button_frame.bind("<Configure>", self._on_button_frame_configure)
        # Keep button frame width locked to canvas width.
        self._sidebar_canvas.bind("<Configure>", self._on_sidebar_canvas_configure)

        # Mouse-wheel scroll while pointer is anywhere in the sidebar.
        # Use a debounced unbind to handle rapid Enter/Leave events caused
        # by the pointer moving between sidebar child widgets.
        self._scroll_unbind_id: Optional[str] = None
        self.sidebar.bind("<Enter>", self._bind_canvas_scroll)
        self.sidebar.bind("<Leave>", self._unbind_canvas_scroll)

        # Content area
        self.content = ttk.Frame(self._paned)

        # Add to paned window — sidebar first (fixed initial width), content expands.
        self._paned.add(self.sidebar, weight=0)
        self._paned.add(self.content, weight=1)

    # ── sidebar scroll helpers ───────────────────────────────────────

    def _on_button_frame_configure(self, _event: Optional[Any] = None) -> None:
        """Update the canvas scroll-region whenever the button frame resizes."""
        self._sidebar_canvas.configure(scrollregion=self._sidebar_canvas.bbox("all"))

    def _on_sidebar_canvas_configure(self, event: Any) -> None:
        """Keep the inner button frame width pinned to the canvas width."""
        self._sidebar_canvas.itemconfig(
            self._button_frame_window, width=event.width
        )

    def _bind_canvas_scroll(self, _event: Optional[Any] = None) -> None:
        """Enable mouse-wheel scrolling (cancels any pending unbind)."""
        if self._scroll_unbind_id is not None:
            self.sidebar.after_cancel(self._scroll_unbind_id)
            self._scroll_unbind_id = None
        self._sidebar_canvas.bind_all(
            "<MouseWheel>", self._on_sidebar_mousewheel
        )

    def _unbind_canvas_scroll(self, _event: Optional[Any] = None) -> None:
        """Schedule a delayed unbind so rapid Enter/Leave across child
        widgets (e.g. buttons inside the canvas) doesn't kill scrolling."""
        self._scroll_unbind_id = self.sidebar.after(
            150, self._do_unbind_canvas_scroll
        )

    def _do_unbind_canvas_scroll(self) -> None:
        """Actually remove the global mouse-wheel binding."""
        self._scroll_unbind_id = None
        try:
            self._sidebar_canvas.unbind_all("<MouseWheel>")
        except Exception:
            pass

    def _on_sidebar_mousewheel(self, event: Any) -> None:
        """Scroll the sidebar canvas vertically with the mouse wheel."""
        self._sidebar_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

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
        # Duplicate-launch / wake detection doesn't need sub-second
        # latency; a 1 s heartbeat drops 5 wakeups/sec to 1.
        self.root.after(1000, self._poll_instance_wake)

    def _poll_instance_wake(self) -> None:
        if self._closing or self._instance_wake_checker is None:
            return
        if self._instance_wake_checker():
            self._restore_main_window()
        self.root.after(1000, self._poll_instance_wake)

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

        # Persist the current window geometry before tearing anything down.
        self._run_shutdown_step("save window geometry", self._save_window_geometry)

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
