from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from eve_aura.modules.locate_window.preset_controller import PresetController
from eve_aura.modules.locate_window.preset_manager import Preset


class _Root:
    def __init__(self):
        self.after_calls = []

    def after(self, delay, callback):
        self.after_calls.append((delay, callback))


class _Logger:
    def __init__(self):
        self.info_calls = []
        self.warning_calls = []
        self.exception_calls = []

    def info(self, *args):
        self.info_calls.append(args)

    def warning(self, *args):
        self.warning_calls.append(args)

    def exception(self, *args):
        self.exception_calls.append(args)


class PresetControllerTests(unittest.TestCase):
    def _controller(self, presets):
        self.root = _Root()
        self.log = _Logger()
        self.status = []
        return PresetController(
            self.root,
            window_factory=mock.Mock(),
            logger=self.log,
            set_status=self.status.append,
            preset_loader=lambda: list(presets),
        )

    def test_auto_restore_is_disabled_by_settings(self):
        loader = mock.Mock(return_value=[Preset("first")])
        controller = PresetController(
            _Root(), mock.Mock(), _Logger(), mock.Mock(), preset_loader=loader
        )

        controller.schedule_auto_restore({"auto_place_window": False})

        loader.assert_not_called()

    def test_auto_restore_schedules_first_preset_after_startup(self):
        preset = Preset("first")
        controller = self._controller([preset])
        controller.apply_preset = mock.Mock()

        controller.schedule_auto_restore({"auto_place_window": True})

        self.assertEqual(self.root.after_calls[0][0], 1200)
        self.root.after_calls[0][1]()
        controller.apply_preset.assert_called_once_with(preset)

    def test_auto_restore_without_presets_is_non_fatal(self):
        controller = self._controller([])

        controller.schedule_auto_restore({"auto_place_window": True})

        self.assertEqual(self.root.after_calls, [])
        self.assertEqual(len(self.log.warning_calls), 1)

    def test_restore_selected_reports_empty_preset_collection(self):
        controller = self._controller([])

        controller.restore_selected()

        self.assertEqual(self.status, ["没有已保存的预设"])

    def test_window_snapshot_matches_saved_region(self):
        region = object()
        handle = mock.Mock(title="EVE - Pilot")
        window = mock.Mock()
        window.current_thumbnail_window_handle = handle
        window.thumbnail_panel.selected_region = region
        window.width.return_value = 320
        window.height.return_value = 200
        window.x.return_value = 10
        window.y.return_value = 20
        window.is_black_mode = False
        saved_region = SimpleNamespace(region=region, name="alert")

        entry = PresetController._entry_from_window(window, [saved_region])

        self.assertEqual(entry.source_title, "EVE - Pilot")
        self.assertEqual(entry.region_name, "alert")
        self.assertEqual((entry.width, entry.height, entry.x, entry.y), (320, 200, 10, 20))
        self.assertFalse(entry.is_black)


if __name__ == "__main__":
    unittest.main()
