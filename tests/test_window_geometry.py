from __future__ import annotations

import ctypes
import types
import unittest
from unittest import mock

from eve_aura.core.shell import ApplicationShell


class GeometryRectTests(unittest.TestCase):
    def setUp(self) -> None:
        self.shell = object.__new__(ApplicationShell)

    def test_absolute_positive(self) -> None:
        self.assertEqual(
            self.shell._geometry_rect("800x600+100+50"),
            (800, 600, 100, 50),
        )

    def test_absolute_negative_left_monitor(self) -> None:
        self.assertEqual(
            self.shell._geometry_rect("800x600+-1920+0"),
            (800, 600, -1920, 0),
        )

    def test_anchored_form_rejected(self) -> None:
        # Tk's "WxH-X-Y" is a right/bottom-anchored offset, NOT an absolute
        # coordinate — we must never treat it as such on load.
        self.assertIsNone(self.shell._geometry_rect("800x600-100-50"))

    def test_wh_only_rejected(self) -> None:
        # The absolute form always carries +X+Y; a bare WxH is not a valid
        # stored geometry (no placement).
        self.assertIsNone(self.shell._geometry_rect("1600x900"))

    def test_invalid_returns_none(self) -> None:
        self.assertIsNone(self.shell._geometry_rect("garbage"))
        self.assertIsNone(self.shell._geometry_rect(""))


class IsRectOnScreenTests(unittest.TestCase):
    def _shell_with_virtual(self, virtual):
        shell = object.__new__(ApplicationShell)
        shell._virtual_screen_rect = lambda: virtual
        return shell

    def test_inside_virtual_screen_is_visible(self) -> None:
        shell = self._shell_with_virtual((0, 0, 1920, 1080))
        self.assertTrue(
            shell._is_rect_on_screen((100, 100, 500, 300))
        )

    def test_fully_offscreen_left_is_rejected(self) -> None:
        shell = self._shell_with_virtual((0, 0, 1920, 1080))
        # window entirely to the left of x=0
        self.assertFalse(
            shell._is_rect_on_screen((100, 100, -500, 100))
        )

    def test_partly_visible_second_monitor_is_accepted(self) -> None:
        shell = self._shell_with_virtual((-1920, 0, 1920, 1080))
        # window mostly off to left but overlapping into second monitor
        self.assertTrue(
            shell._is_rect_on_screen((100, 100, -1880, 100))
        )

    def test_no_virtual_falls_back_to_tk_primary_screen(self) -> None:
        root = mock.MagicMock()
        root.winfo_screenwidth.return_value = 1920
        root.winfo_screenheight.return_value = 1080
        shell = object.__new__(ApplicationShell)
        shell.root = root
        shell._virtual_screen_rect = lambda: None
        self.assertTrue(
            shell._is_rect_on_screen((10, 10, 100, 100))
        )
        self.assertFalse(
            shell._is_rect_on_screen((10, 10, 4000, 100))
        )


class LoadWindowGeometryTests(unittest.TestCase):
    def test_missing_returns_none(self) -> None:
        shell = object.__new__(ApplicationShell)
        shell._virtual_screen_rect = lambda: (0, 0, 2560, 1440)
        shell.log = mock.MagicMock()
        shell.config_manager = types.SimpleNamespace(all=lambda ns: {})
        self.assertIsNone(shell._load_window_geometry())

    def test_valid_geometry_returned(self) -> None:
        shell = object.__new__(ApplicationShell)
        shell._virtual_screen_rect = lambda: (0, 0, 2560, 1440)
        shell.log = mock.MagicMock()
        shell.config_manager = types.SimpleNamespace(
            all=lambda ns: {"window_geometry": "1200x800+100+50"}
        )
        self.assertEqual(shell._load_window_geometry(), "1200x800+100+50")

    def test_offscreen_geometry_rejected(self) -> None:
        shell = object.__new__(ApplicationShell)
        shell._virtual_screen_rect = lambda: (0, 0, 1920, 1080)
        shell.log = mock.MagicMock()
        shell.config_manager = types.SimpleNamespace(
            all=lambda ns: {"window_geometry": "500x400+9999+9999"}
        )
        self.assertIsNone(shell._load_window_geometry())

    def test_tiny_geometry_rejected(self) -> None:
        shell = object.__new__(ApplicationShell)
        shell._virtual_screen_rect = lambda: (0, 0, 1920, 1080)
        shell.log = mock.MagicMock()
        shell.config_manager = types.SimpleNamespace(
            all=lambda ns: {"window_geometry": "100x80+10+10"}
        )
        self.assertIsNone(shell._load_window_geometry())


class SaveWindowGeometryTests(unittest.TestCase):
    def test_save_persists_absolute_geometry(self) -> None:
        root = mock.MagicMock()
        root.geometry.return_value = "1100x700-2000+40"
        root.winfo_x.return_value = -868
        root.winfo_y.return_value = 40
        root.state.return_value = "normal"
        calls: list[tuple] = []

        class _CM:
            def set(self, ns, key, value):
                calls.append((ns, key, value))

        shell = object.__new__(ApplicationShell)
        shell.root = root
        shell._virtual_screen_rect = lambda: (-2560, 0, 2048, 1524)
        shell.log = mock.MagicMock()
        shell.config_manager = _CM()
        shell._save_window_geometry()

        # Position is taken from winfo (absolute), size from the wm geometry
        # WxH prefix — so a right-anchored Tk geometry still saves the real
        # absolute placement.
        self.assertEqual(
            calls, [("shell", "window_geometry", "1100x700+-868+40")]
        )

    def test_save_skips_minimized_window(self) -> None:
        root = mock.MagicMock()
        root.geometry.return_value = "1100x700+80+40"
        root.winfo_x.return_value = 80
        root.winfo_y.return_value = 40
        root.state.return_value = "iconic"

        class _CM:
            def set(self, *a, **kw):
                raise AssertionError("should not persist minimized window")

        shell = object.__new__(ApplicationShell)
        shell.root = root
        shell._virtual_screen_rect = lambda: (0, 0, 1920, 1080)
        shell.log = mock.MagicMock()
        shell.config_manager = _CM()
        shell._save_window_geometry()

    def test_save_skips_minimized_size(self) -> None:
        root = mock.MagicMock()
        root.geometry.return_value = "160x80+0+0"
        root.winfo_x.return_value = 0
        root.winfo_y.return_value = 0
        root.state.return_value = "normal"

        class _CM:
            def set(self, *a, **kw):
                raise AssertionError("should not persist tiny size")

        shell = object.__new__(ApplicationShell)
        shell.root = root
        shell._virtual_screen_rect = lambda: (0, 0, 1920, 1080)
        shell.log = mock.MagicMock()
        shell.config_manager = _CM()
        shell._save_window_geometry()


class VirtualScreenRectTests(unittest.TestCase):
    def test_windows_returns_metrics(self) -> None:
        shell = object.__new__(ApplicationShell)
        with mock.patch.object(ctypes.windll.user32, "GetSystemMetrics") as gsm:
            # SM_X, SM_Y, SM_CX, SM_CY in call order
            gsm.side_effect = [-1920, 0, 3840, 1080]
            rect = shell._virtual_screen_rect()
        self.assertEqual(rect, (-1920, 0, 1920, 1080))


if __name__ == "__main__":
    unittest.main()