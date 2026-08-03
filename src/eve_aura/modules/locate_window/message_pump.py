"""
Windows message pump manager and processors.

Handles Windows message interception for features like:
- WindowKeeper: Ensures the thumbnail source window is still alive
- HotKeyManager: Global hotkey registration
- GroupSwitchManager: Automatic window group switching
- FlashCloner: Quick clone on window activation

Equivalent to the C# MessagePumpManager + MessagePumpProcessors.
"""

from typing import Dict, Optional

from .native.message import MSG
from .native import (
    register_hot_key, unregister_hot_key,
    MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT,
    WM_SHELLHOOK, WM_HOTKEY,
    HSHELL_WINDOWCREATED, HSHELL_WINDOWDESTROYED, HSHELL_WINDOWACTIVATED,
    HSHELL_RUDEAPPACTIVATED, HSHELL_FLASH,
    set_foreground_window, is_window, get_window_text,
)


class MessagePumpProcessor:
    """Base class for message pump processors."""

    def __init__(self):
        self._form = None

    @property
    def form(self):
        return self._form

    def initialize(self, form):
        """Called when the processor is registered."""
        self._form = form

    def process(self, msg_type: int, wparam: int, lparam: int) -> bool:
        """
        Process a Windows message.
        Returns True if the message was handled and should not be further processed.
        """
        return False

    def dispose(self):
        """Called when the processor is unregistered."""
        pass


class WindowKeeper(MessagePumpProcessor):
    """
    Monitors the cloned window for destruction.
    If the source window is destroyed, the thumbnail is automatically removed.
    """

    def initialize(self, form):
        super().initialize(form)

    def process(self, msg_type: int, wparam: int, lparam: int) -> bool:
        if msg_type == WM_SHELLHOOK:
            if wparam == HSHELL_WINDOWDESTROYED:
                # Check if destroyed window is our current thumbnail source
                current = self._form.current_thumbnail_window_handle
                if current and current.handle == lparam:
                    self._form.unset_thumbnail()
        return False


class HotKeyManager(MessagePumpProcessor):
    """
    Manages global hotkeys for OnTopReplica.

    Default hotkeys:
    - Ctrl+Alt+R: Restore window
    - Ctrl+Alt+T: Toggle always-on-top
    - Ctrl+Alt+F: Toggle fullscreen
    """

    HOTKEY_RESTORE = 0x1001
    HOTKEY_TOGGLE_TOPMOST = 0x1002
    HOTKEY_TOGGLE_FULLSCREEN = 0x1003

    def __init__(self):
        super().__init__()
        self._registered = False

    def initialize(self, form):
        super().initialize(form)
        hwnd = int(form.winId())

        # Register default hotkeys.
        # Only the first window's registration succeeds because Windows
        # enforces system-wide uniqueness on the key combination.  Later
        # windows will get FALSE from RegisterHotKey, which we silently
        # accept — their _registered flag stays False and process() is
        # a no-op.
        r1 = register_hot_key(hwnd, self.HOTKEY_RESTORE,
                             MOD_CONTROL | MOD_ALT, 0x52)  # Ctrl+Alt+R
        r2 = register_hot_key(hwnd, self.HOTKEY_TOGGLE_TOPMOST,
                             MOD_CONTROL | MOD_ALT, 0x54)  # Ctrl+Alt+T
        r3 = register_hot_key(hwnd, self.HOTKEY_TOGGLE_FULLSCREEN,
                             MOD_CONTROL | MOD_ALT, 0x46)  # Ctrl+Alt+F
        self._registered = r1 and r2 and r3

    def process(self, msg_type: int, wparam: int, lparam: int) -> bool:
        if not self._registered:
            return False
        if msg_type == WM_HOTKEY:
            if wparam == self.HOTKEY_RESTORE:
                self._form.ensure_visible()
                return True
            elif wparam == self.HOTKEY_TOGGLE_FULLSCREEN:
                self._form.fullscreen_manager.toggle()
                return True
        return False

    def dispose(self):
        if self._registered and self._form:
            hwnd = int(self._form.winId())
            for hotkey_id in [self.HOTKEY_RESTORE, self.HOTKEY_TOGGLE_TOPMOST,
                              self.HOTKEY_TOGGLE_FULLSCREEN]:
                unregister_hot_key(hwnd, hotkey_id)


class GroupSwitchManager(MessagePumpProcessor):
    """
    Monitors window activation events and switches the thumbnail
    to the active window if it's part of the designated group.
    """

    def __init__(self):
        super().__init__()
        self._enabled = False
        self._group_handles: list = []
        self._current_index = 0

    def enable_group_mode(self, handles: list):
        """Enable group switching on a list of WindowHandle objects."""
        self._group_handles = list(handles)
        self._enabled = True
        self._current_index = 0

    def disable_group_mode(self):
        """Disable group switching."""
        self._enabled = False
        self._group_handles = []

    def process(self, msg_type: int, wparam: int, lparam: int) -> bool:
        if not self._enabled:
            return False

        if msg_type == WM_SHELLHOOK:
            if wparam in (HSHELL_WINDOWACTIVATED, HSHELL_RUDEAPPACTIVATED):
                # Check if activated window is in our group
                for i, handle in enumerate(self._group_handles):
                    if handle.handle == lparam:
                        self._current_index = i
                        # Switch thumbnail to this window
                        if self._form:
                            self._form.set_thumbnail(handle, None)
                        return False  # Don't consume the message

        return False

    def dispose(self):
        self.disable_group_mode()


class FlashCloner(MessagePumpProcessor):
    """
    Listens for window flash events and can clone the flashing window.
    This allows quick "peek" at windows that request attention.
    """

    def __init__(self):
        super().__init__()
        self._flash_targets = set()

    def process(self, msg_type: int, wparam: int, lparam: int) -> bool:
        if msg_type == WM_SHELLHOOK and wparam == HSHELL_FLASH:
            # A window is flashing for attention
            # Could be used for quick-clone feature
            pass
        return False


class MessagePumpManager:
    """
    Per-window coordinator for message pump processors.

    Creates a set of ``MessagePumpProcessor`` instances (WindowKeeper,
    HotKeyManager, GroupSwitchManager, FlashCloner) and registers them
    with the shared ``SharedShellHook`` singleton so that shell hook
    and hotkey messages are dispatched to the correct window.

    No longer installs its own native event filter or calls
    ``RegisterShellHookWindow`` — those are managed once by
    ``SharedShellHook`` for the entire process.
    """

    def __init__(self, main_window, enable_hotkeys: bool = True):
        self._main_window = main_window
        self._enable_hotkeys = enable_hotkeys
        self._processors: Dict[str, MessagePumpProcessor] = {}

    def initialize(self):
        """Create processors and register them with the shared shell hook."""
        from .shared_shell_hook import SharedShellHook
        hook = SharedShellHook()

        self._register("WindowKeeper", WindowKeeper(), hook)
        if self._enable_hotkeys:
            self._register("HotKeyManager", HotKeyManager(), hook)
        self._register("GroupSwitchManager", GroupSwitchManager(), hook)
        self._register("FlashCloner", FlashCloner(), hook)

    def _register(self, name: str, processor: MessagePumpProcessor, hook) -> None:
        """Register a single processor with both this manager and the shared hook."""
        self._processors[name] = processor
        processor.initialize(self._main_window)
        hook.register_processor(processor)

    def get_processor(self, name: str) -> Optional[MessagePumpProcessor]:
        """Get a registered processor by name."""
        return self._processors.get(name)

    def dispose(self):
        """Unregister all processors from the shared hook and dispose them."""
        from .shared_shell_hook import SharedShellHook
        hook = SharedShellHook()

        for processor in self._processors.values():
            hook.unregister_processor(processor)
            try:
                processor.dispose()
            except Exception:
                pass
        self._processors.clear()


