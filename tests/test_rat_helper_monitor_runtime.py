from __future__ import annotations

import types
import unittest
from unittest import mock

import numpy as np

from eve_aura.modules.rat_helper.services.monitor_runtime import run_monitoring_loop


class _StopAfterSamples:
    def __init__(self, sample_count: int) -> None:
        self.sample_count = sample_count
        self.wait_calls = 0
        self.region = None

    def wait(self, _timeout: float) -> bool:
        self.wait_calls += 1
        if self.wait_calls >= self.sample_count:
            self.region.is_monitoring = False
        return False


class RatHelperMonitorRuntimeTests(unittest.TestCase):
    def test_immediate_drop_plays_one_alert(self) -> None:
        counts = iter([5, 5, 4, 4, 4])
        audio_keys: list[str] = []
        logs: list[str] = []
        statuses: list[str] = []
        stop_event = _StopAfterSamples(5)
        app = types.SimpleNamespace(
            process_pool=None,
            preview_enabled=False,
            audio_service=types.SimpleNamespace(
                play_beep_async=lambda key: audio_keys.append(key)
            ),
            screen_capture=types.SimpleNamespace(close_current_thread=lambda: None),
        )
        region = types.SimpleNamespace(
            app=app,
            name="区域1",
            is_monitoring=True,
            capture_region=(0, 0, 20, 20),
            _enabled=True,
            _interval=0.0,
            _expected_count=5,
            _stop_event=stop_event,
            _capture_frame_bgr=lambda: np.zeros((20, 20, 3), dtype=np.uint8),
            _schedule_status_update=lambda text, _color: statuses.append(text),
            _log_callback=logs.append,
            display_canvas=None,
            _last_ui_update_ts=0.0,
            ui_refresh_interval=0.2,
        )
        stop_event.region = region

        def detection(_app, _frame):
            return {
                "valid": True,
                "count": next(counts),
                "boxes": [],
                "polarity": "light",
            }

        with mock.patch(
            "eve_aura.modules.rat_helper.services.monitor_runtime.run_digit_detection",
            side_effect=detection,
        ):
            run_monitoring_loop(region)

        self.assertEqual(len(audio_keys), 1)
        self.assertIn("5-4", audio_keys[0])
        self.assertTrue(any("5 → 4" in message for message in logs))
        self.assertEqual(statuses[-1], "当前数量：4 / 5")


if __name__ == "__main__":
    unittest.main()
