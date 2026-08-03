"""
Fullscreen mode manager for OnTopReplica.

Handles three fullscreen modes:
- Standard: Cover the current screen's working area (no taskbar)
- Fullscreen: Cover the entire current screen
- AllScreens: Cover all connected screens

Equivalent to the C# FullscreenFormManager class.
"""

from PyQt5.QtCore import QPoint, QSize, QRect
from PyQt5.QtWidgets import QDesktopWidget, QApplication
from PyQt5.QtCore import Qt


class FullscreenMode:
    """Fullscreen mode constants."""
    STANDARD = "standard"
    FULLSCREEN = "fullscreen"
    ALL_SCREENS = "all_screens"


class FullscreenManager:
    """Manages fullscreen state for the main window."""

    def __init__(self, main_window):
        self._main_window = main_window
        self._settings = None  # Will be lazy-loaded
        self._is_fullscreen = False
        self._pre_fullscreen_pos = QPoint(0, 0)
        self._pre_fullscreen_size = QSize(320, 240)
        self._pre_fullscreen_flags = None

    @property
    def is_fullscreen(self) -> bool:
        return self._is_fullscreen

    def toggle(self):
        """Toggle fullscreen mode on/off."""
        if self._is_fullscreen:
            self.switch_back()
        else:
            self.switch_fullscreen()

    def switch_fullscreen(self, mode: str = None):
        """Enter fullscreen mode."""
        if not self._main_window.thumbnail_panel.is_showing_thumbnail:
            return

        if mode is None:
            from ..settings_bridge import get_settings
            mode = get_settings().get_fullscreen_mode()

        # Close side panels
        self._main_window.close_side_panel()

        if not self._is_fullscreen:
            # Store pre-fullscreen state
            self._pre_fullscreen_pos = self._main_window.pos()
            self._pre_fullscreen_size = self._main_window.size()
            self._pre_fullscreen_flags = self._main_window.windowFlags()
            self._is_fullscreen = True

        # Apply fullscreen geometry
        self._move_to_fullscreen_mode(mode)

        # Common setup
        self._common_complete_switch(True)

    def switch_back(self):
        """Exit fullscreen mode."""
        if not self._is_fullscreen:
            return

        # Restore pre-fullscreen state
        if self._pre_fullscreen_flags is not None:
            self._main_window.setWindowFlags(self._pre_fullscreen_flags)

        self._main_window.move(self._pre_fullscreen_pos)
        self._main_window.resize(self._pre_fullscreen_size)
        self._main_window.refresh_aspect_ratio()

        self._common_complete_switch(False)

    def _move_to_fullscreen_mode(self, mode: str):
        """Move window to cover the screen(s) based on the fullscreen mode."""
        desktop = QDesktopWidget()
        current_screen_idx = desktop.screenNumber(self._main_window)

        if mode == FullscreenMode.STANDARD:
            rect = desktop.availableGeometry(current_screen_idx)
        elif mode == FullscreenMode.FULLSCREEN:
            rect = desktop.screenGeometry(current_screen_idx)
        elif mode == FullscreenMode.ALL_SCREENS:
            # Virtual desktop spanning all screens
            rect = QRect()
            for i in range(desktop.screenCount()):
                rect = rect.united(desktop.screenGeometry(i))
        else:
            rect = desktop.availableGeometry(current_screen_idx)

        self._main_window.setGeometry(rect)

    def _common_complete_switch(self, enabled: bool):
        """Apply common UI changes when switching fullscreen on/off."""
        self._is_fullscreen = enabled

        # TopMost only when NOT in fullscreen
        if enabled:
            self._main_window.setWindowFlags(
                self._main_window.windowFlags() & ~Qt.WindowStaysOnTopHint
            )
        else:
            self._main_window.setWindowFlags(
                self._main_window.windowFlags() | Qt.WindowStaysOnTopHint
            )

        self._main_window.show()

    def switch_fullscreen_to_mode(self, mode: str):
        """Switch to a specific fullscreen mode (if already in fullscreen)."""
        if self._is_fullscreen:
            self._move_to_fullscreen_mode(mode)
            self._main_window.show()
