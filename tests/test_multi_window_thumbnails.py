from __future__ import annotations

import unittest
from unittest.mock import Mock, patch

from eve_aura.modules.multi_window.config import ThumbnailConfiguration
from eve_aura.modules.multi_window.thumbnails import ThumbnailManager


class ThumbnailActiveStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manager = ThumbnailManager(
            Mock(), ThumbnailConfiguration(), Mock(), Mock()
        )
        self.first = Mock()
        self.second = Mock()
        self.manager.views = {11: self.first, 22: self.second}

    @patch("eve_aura.modules.multi_window.thumbnails.win32.get_foreground_window", return_value=11)
    def test_unchanged_active_window_does_not_redraw(self, _foreground) -> None:
        self.manager.active_hwnd = 11

        self.manager.update_active_state()

        self.first.set_active.assert_not_called()
        self.second.set_active.assert_not_called()

    @patch("eve_aura.modules.multi_window.thumbnails.win32.get_foreground_window", return_value=22)
    def test_changed_active_window_updates_each_preview_once(self, _foreground) -> None:
        self.manager.active_hwnd = 11

        self.manager.update_active_state()

        self.first.set_active.assert_called_once_with(False, force=False)
        self.second.set_active.assert_called_once_with(True, force=False)
        self.assertEqual(self.manager.active_hwnd, 22)

    @patch("eve_aura.modules.multi_window.thumbnails.win32.get_foreground_window", return_value=0)
    def test_non_eve_foreground_keeps_last_active_client(self, _foreground) -> None:
        self.manager.active_hwnd = 11

        self.manager.update_active_state()

        self.assertEqual(self.manager.active_hwnd, 11)
        self.first.set_active.assert_not_called()


if __name__ == "__main__":
    unittest.main()
