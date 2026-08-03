"""Base module interface for EVE-Aura.

Every feature module MUST implement BaseModule.  The ApplicationShell
discovers modules and interacts with them exclusively through this
interface — never through module-specific APIs.

Module lifecycle:
    1. __init__()      — created by ModuleRegistry
    2. install(shell)  — receive shell/services references; build views
    3. on_app_ready()  — all modules installed; apply startup settings
    4. (user clicks tab)
    5. on_activate()   — tab becomes visible
    6. on_deactivate() — tab hidden
    7. on_app_closing()— graceful shutdown
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from tkinter import ttk
from typing import TYPE_CHECKING, Any, Mapping, Optional

from eve_aura.core.events import EventSubscription, Handler

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


# ── Manifest (lightweight registration record) ─────────────────────

@dataclass
class ModuleManifest:
    """Describes a module for the registry. No heavy imports needed."""

    module_id: str                    # unique, e.g. "local_alert"
    module_name: str                  # display name, e.g. "本地预警"
    icon: str = ""                    # optional icon key
    sort_order: int = 0               # lower = further left in sidebar
    enabled: bool = True              # can be disabled by config


# ── Base class ─────────────────────────────────────────────────────

class BaseModule(ABC):
    """Abstract base for all feature modules.

    Subclasses must set `manifest` as a class attribute and implement
    all abstract methods.
    """

    # Set by subclass
    manifest: ModuleManifest

    def __init__(self):
        self._shell: Optional["ApplicationShell"] = None
        self._view: Optional[ttk.Frame] = None
        self._lifecycle_closed = False
        self._event_subscriptions: list[EventSubscription] = []

    # ── properties ─────────────────────────────────────────────────

    @property
    def shell(self) -> "ApplicationShell":
        """The ApplicationShell that owns this module (set after install)."""
        shell = getattr(self, "_shell", None)
        if shell is None:
            raise RuntimeError(f"{self.manifest.module_id}: shell not installed yet")
        return shell

    @property
    def module_id(self) -> str:
        return self.manifest.module_id

    @property
    def module_name(self) -> str:
        return self.manifest.module_name

    @property
    def view(self) -> Optional[ttk.Frame]:
        """The module's root UI frame (created by create_view)."""
        return getattr(self, "_view", None)

    # ── lifecycle (implemented by subclasses) ──────────────────────

    @abstractmethod
    def install(self, shell: "ApplicationShell") -> None:
        """Called once after construction. The module receives references
        to the shell and all shared services.

        Subclasses MUST:
        - Store `self._shell = shell`
        - Build their UI via `self._view = self.create_view(parent)`
        - Subscribe to EventBus topics if needed
        """
        ...

    @abstractmethod
    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        """Build and return the module's main UI frame.

        Called by install(). The returned frame will be placed into the
        shell's content area when this module is activated.
        """
        ...

    def on_activate(self) -> None:
        """Called when the user switches to this module's tab."""

    def on_deactivate(self) -> None:
        """Called when the user switches away from this module's tab."""

    def on_app_ready(self, settings: Mapping[str, Any]) -> None:
        """Called after every module is installed.

        Modules may inspect application settings and schedule their own startup
        actions here. The shell deliberately does not know module internals.
        """

    def on_app_closing(self) -> None:
        """Called when the app is about to exit. Stop threads/pools here."""

    def _close_once(self) -> bool:
        """Run the module shutdown hook at most once.

        This is a framework entry point used by ``ApplicationShell``.  The
        closed flag is set before invoking user code so a re-entrant shutdown
        cannot call the same module twice.  Exceptions deliberately propagate
        to the shell, which logs them and continues shutting down other
        modules and services.
        """
        if getattr(self, "_lifecycle_closed", False):
            return False
        self._lifecycle_closed = True
        try:
            self.on_app_closing()
        finally:
            subscriptions = getattr(self, "_event_subscriptions", [])
            for subscription in reversed(subscriptions):
                subscription.dispose()
            subscriptions.clear()
        return True

    # ── helpers for subclasses ─────────────────────────────────────

    @property
    def log(self):
        """Shortcut to the module's logger."""
        return self.shell.log_service.get_logger(self.module_id)

    @property
    def bus(self):
        """Shortcut to the EventBus."""
        return self.shell.event_bus

    @property
    def config(self):
        """Shortcut to ConfigManager for this module's namespace."""
        return self.shell.config_manager

    @property
    def screen_capture(self):
        """Shortcut to the shared ScreenCapture."""
        return self.shell.screen_capture

    @property
    def audio(self):
        """Shortcut to the process-wide AudioService."""
        return self.shell.audio_service

    @property
    def process_pool(self):
        """Shortcut to the process-wide CPU worker pool."""
        return self.shell.process_pool

    def subscribe_event(self, topic: str, handler: Handler) -> EventSubscription:
        """Subscribe for this module's lifetime and return its handle."""
        subscription = self.bus.subscribe(topic, handler)
        subscriptions = getattr(self, "_event_subscriptions", None)
        if subscriptions is None:
            subscriptions = []
            self._event_subscriptions = subscriptions
        subscriptions.append(subscription)
        return subscription
