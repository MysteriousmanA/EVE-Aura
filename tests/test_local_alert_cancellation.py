from __future__ import annotations

import threading
import unittest
from types import SimpleNamespace

from eve_aura.modules.local_alert.services.control import (
    _make_forward_runner,
    _make_reverse_runner,
)


class _Audio:
    def __init__(self, initialized):
        self.initialized = initialized

    def initialize(self):
        self.initialized.set()
        return True


class _Capture:
    def __init__(self):
        self.closed = []

    def close_current_thread(self):
        self.closed.append(True)


def _monitor_app(*, reverse=False):
    initialized = threading.Event()
    capture = _Capture()
    app = SimpleNamespace(
        audio_service=_Audio(initialized),
        screen_capture=capture,
        state_lock=threading.Lock(),
        is_monitoring=not reverse,
        reverse_is_monitoring=reverse,
        capture_region=None,
        reverse_capture_region=None,
        processing_scale=0.5,
        red_pixel_threshold=3,
        check_interval=30.0,
        reverse_alert_stable_time=3,
        preview_enabled=False,
        reverse_preview_enabled=False,
        ui_refresh_interval=0.2,
    )
    return app, initialized, capture


class LocalAlertCancellationTests(unittest.TestCase):
    def test_forward_runner_stop_interrupts_monitor_wait_without_app_event(self):
        app, initialized, capture = _monitor_app()
        runner = _make_forward_runner(app)
        runner.start()
        self.assertTrue(initialized.wait(1.0))

        self.assertTrue(runner.stop(timeout=1.0))

        self.assertFalse(hasattr(app, "stop_event"))
        self.assertEqual(capture.closed, [True])

    def test_reverse_runner_stop_interrupts_monitor_wait_without_app_event(self):
        app, initialized, capture = _monitor_app(reverse=True)
        runner = _make_reverse_runner(app)
        runner.start()
        self.assertTrue(initialized.wait(1.0))

        self.assertTrue(runner.stop(timeout=1.0))

        self.assertFalse(hasattr(app, "reverse_stop_event"))
        self.assertEqual(capture.closed, [True])


if __name__ == "__main__":
    unittest.main()
