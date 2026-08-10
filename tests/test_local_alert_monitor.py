"""Tests for the local-alert multi-monitor (预警屏幕) setting."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest import mock

from eve_aura.modules.local_alert.config import parameters
from eve_aura.modules.local_alert.config.region_cache import _parse_region_from_text
from eve_aura.modules.local_alert.config.region_text import COORD_PATTERN
from eve_aura.modules.local_alert.ui.selectors import (
    _region_from_drag,
    get_monitor_display_names,
    get_target_monitor,
)


class _Var:
    """Minimal stand-in for tk.BooleanVar / tk.IntVar."""

    def __init__(self, value=False):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


def _make_app(monitor_index=0, monitor_id=None):
    app = SimpleNamespace()
    app.check_interval = 0.5
    app.red_pixel_threshold = 3
    app.alert_popup_window_enabled = True
    app.reverse_alert_duration = 5
    app.reverse_alert_stable_time = 3
    app.monitor_index = monitor_index
    app.monitor_id = monitor_id
    app.minimize_to_tray_enabled = _Var(False)
    app.show_log_enabled = _Var(True)
    app.show_region_overlay_var = _Var(False)
    app.show_reverse_overlay_var = _Var(False)
    app.auto_reverse_on_alert_var = _Var(False)
    app.interval_var = _Var(0.5)
    app.red_threshold_var = _Var(3)
    app.alert_popup_window_var = _Var(True)
    app.reverse_alert_duration_var = _Var(5)
    app.reverse_alert_stable_time_var = _Var(3)
    app.messages = []
    app.log_message = lambda message: app.messages.append(message)
    return app


class DragRegionOriginTests(unittest.TestCase):
    """拖拽坐标是窗口相对坐标，保存时必须加上窗口原点（目标屏幕 left/top）。"""

    def test_secondary_monitor_origin_added(self) -> None:
        # 副屏在主屏左侧: 原点 (-2560, 84)
        region = _region_from_drag(400, 300, 800, 600, -2560, 84)
        self.assertEqual(region, (-2160, 384, 400, 300))

    def test_primary_monitor_origin_is_zero(self) -> None:
        region = _region_from_drag(400, 300, 800, 600, 0, 0)
        self.assertEqual(region, (400, 300, 400, 300))

    def test_drag_direction_does_not_matter(self) -> None:
        forward = _region_from_drag(400, 300, 800, 600, -2560, 84)
        backward = _region_from_drag(800, 600, 400, 300, -2560, 84)
        self.assertEqual(forward, backward)


class RegionTextNegativeCoordTests(unittest.TestCase):
    """屏幕位于主屏左侧/上方时，区域坐标为负值，文本解析必须支持。"""

    def test_parse_region_accepts_negative_coordinates(self) -> None:
        region = _parse_region_from_text(
            "(x1=-1920, y1=0, x2=-960, y2=540, 960x540)"
        )
        self.assertEqual(region, (-1920, 0, 960, 540))

    def test_parse_region_accepts_negative_y(self) -> None:
        region = _parse_region_from_text(
            "x1=0, y1=-100, x2=800, y2=380, 800x480"
        )
        self.assertEqual(region, (0, -100, 800, 480))

    def test_coord_pattern_matches_negative_coordinates(self) -> None:
        match = re.search(
            COORD_PATTERN, "x1=-1920, y1=-100, x2=-960, y2=440, 960x540"
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "-1920")
        self.assertEqual(match.group(2), "-100")
        self.assertEqual(match.group(3), "-960")
        self.assertEqual(match.group(4), "440")


def _params_env(tmp):
    """Patch the parameters module so cache writes hit `tmp` and
    ``tk.BooleanVar`` defaults don't require a live Tk root."""
    return [
        mock.patch(
            "eve_aura.modules.local_alert.config.parameters.get_cache_dir",
            return_value=tmp,
        ),
        mock.patch(
            "eve_aura.modules.local_alert.config.parameters.tk.BooleanVar",
            lambda value=False: _Var(value),
        ),
    ]


class MonitorIndexParamsTests(unittest.TestCase):
    def test_monitor_index_round_trip(self) -> None:
        app = _make_app(monitor_index=1, monitor_id="DISPLAY#SECONDARY")
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            for patcher in _params_env(tmp):
                stack.enter_context(patcher)
            parameters.save_parameters_to_cache(app)
            with open(
                os.path.join(tmp, "ParameterCache.json"), "r", encoding="utf-8"
            ) as f:
                saved = json.load(f)
            self.assertEqual(saved["monitor_index"], 1)
            self.assertEqual(saved["monitor_id"], "DISPLAY#SECONDARY")

            fresh = _make_app(monitor_index=0)
            parameters.load_parameters_from_cache(fresh)
        self.assertEqual(fresh.monitor_index, 1)
        self.assertEqual(fresh.monitor_id, "DISPLAY#SECONDARY")

    def test_missing_monitor_index_keeps_app_default(self) -> None:
        app = _make_app(monitor_index=0)
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            with open(
                os.path.join(tmp, "ParameterCache.json"), "w", encoding="utf-8"
            ) as f:
                json.dump({"check_interval": 1.0}, f)
            for patcher in _params_env(tmp):
                stack.enter_context(patcher)
            parameters.load_parameters_from_cache(app)
        self.assertEqual(app.monitor_index, 0)
        self.assertIsNone(app.monitor_id)


class _FakeScreenCapture:
    def __init__(self, monitors):
        self._monitors = monitors

    def get_monitors(self):
        return self._monitors


_MONITORS = [
    {"left": 0, "top": 0, "width": 1920, "height": 1080},
    {"left": 1920, "top": 0, "width": 2560, "height": 1440},
]

# 带稳定标识的屏幕列表（模拟拔插后枚举顺序变化: 副屏现在排在第 0 位）
_MONITORS_ID = [
    {
        "left": -2560, "top": 84, "width": 2560, "height": 1440,
        "unique_id": "DISPLAY#SECONDARY",
    },
    {
        "left": 0, "top": 0, "width": 2560, "height": 1600,
        "unique_id": "DISPLAY#PRIMARY",
    },
]


class TargetMonitorTests(unittest.TestCase):
    def test_returns_selected_monitor(self) -> None:
        app = SimpleNamespace(
            monitor_index=1,
            screen_capture=_FakeScreenCapture(_MONITORS),
        )
        mon = get_target_monitor(app)
        self.assertEqual(mon["left"], 1920)
        self.assertEqual(mon["width"], 2560)

    def test_primary_monitor_selected_by_default(self) -> None:
        app = SimpleNamespace(
            monitor_index=0,
            screen_capture=_FakeScreenCapture(_MONITORS),
        )
        mon = get_target_monitor(app)
        self.assertEqual(mon["left"], 0)

    def test_out_of_range_falls_back_to_none(self) -> None:
        app = SimpleNamespace(
            monitor_index=5,
            screen_capture=_FakeScreenCapture(_MONITORS),
        )
        self.assertIsNone(get_target_monitor(app))

    def test_negative_index_returns_none(self) -> None:
        app = SimpleNamespace(
            monitor_index=-1,
            screen_capture=_FakeScreenCapture(_MONITORS),
        )
        self.assertIsNone(get_target_monitor(app))

    def test_monitor_enumeration_error_returns_none(self) -> None:
        class _Broken:
            def get_monitors(self):
                raise RuntimeError("mss unavailable")

        app = SimpleNamespace(monitor_index=0, screen_capture=_Broken())
        self.assertIsNone(get_target_monitor(app))


class TargetMonitorByIdTests(unittest.TestCase):
    """monitor_id 优先匹配：拔插后枚举顺序变化也能锁定同一物理屏幕。"""

    def test_id_match_beats_saved_index(self) -> None:
        # 保存时副屏在第 1 位，拔插后副屏排到第 0 位
        app = SimpleNamespace(
            monitor_index=1,
            monitor_id="DISPLAY#SECONDARY",
            screen_capture=_FakeScreenCapture(_MONITORS_ID),
        )
        mon = get_target_monitor(app)
        self.assertEqual(mon["left"], -2560)
        self.assertEqual(mon["unique_id"], "DISPLAY#SECONDARY")

    def test_id_not_found_falls_back_to_index(self) -> None:
        app = SimpleNamespace(
            monitor_index=1,
            monitor_id="DISPLAY#GONE",
            screen_capture=_FakeScreenCapture(_MONITORS_ID),
        )
        mon = get_target_monitor(app)
        self.assertEqual(mon["unique_id"], "DISPLAY#PRIMARY")

    def test_id_not_found_and_index_out_of_range_returns_none(self) -> None:
        app = SimpleNamespace(
            monitor_index=9,
            monitor_id="DISPLAY#GONE",
            screen_capture=_FakeScreenCapture(_MONITORS_ID),
        )
        self.assertIsNone(get_target_monitor(app))

    def test_resolve_monitor_index_matches_by_id(self) -> None:
        from eve_aura.modules.local_alert.ui.selectors import resolve_monitor_index

        app = SimpleNamespace(
            monitor_index=1,
            monitor_id="DISPLAY#SECONDARY",
            screen_capture=_FakeScreenCapture(_MONITORS_ID),
        )
        self.assertEqual(resolve_monitor_index(app), 0)

    def test_resolve_monitor_index_without_id_returns_saved_index(self) -> None:
        from eve_aura.modules.local_alert.ui.selectors import resolve_monitor_index

        app = SimpleNamespace(
            monitor_index=1,
            monitor_id=None,
            screen_capture=_FakeScreenCapture(_MONITORS_ID),
        )
        self.assertEqual(resolve_monitor_index(app), 1)


class MonitorDisplayNamesTests(unittest.TestCase):
    def test_marks_primary_and_keeps_enumeration_order(self) -> None:
        app = SimpleNamespace(
            screen_capture=_FakeScreenCapture(_MONITORS),
        )
        self.assertEqual(
            get_monitor_display_names(app),
            ["屏幕 1（主屏幕）", "屏幕 2"],
        )

    def test_no_monitors_falls_back_to_single_primary_entry(self) -> None:
        app = SimpleNamespace(screen_capture=_FakeScreenCapture([]))
        self.assertEqual(get_monitor_display_names(app), ["屏幕 1（主屏幕）"])


if __name__ == "__main__":
    unittest.main()
