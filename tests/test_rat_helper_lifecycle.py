from __future__ import annotations

import threading
import types
import unittest

from eve_aura.modules.rat_helper.app import RatHelperView


class _PoolWorker:
    def __init__(self) -> None:
        self.stop_calls = 0

    def is_alive(self) -> bool:
        return True

    def stop(self, timeout: float) -> bool:
        self.stop_calls += 1
        self.timeout = timeout
        return True


class RatHelperLifecycleTests(unittest.TestCase):
    def test_shutdown_stops_pool_worker_without_requiring_join(self) -> None:
        worker = _PoolWorker()
        overlay = types.SimpleNamespace(hide=lambda: None)
        region = types.SimpleNamespace(
            _stop_event=threading.Event(),
            _state_lock=threading.Lock(),
            is_monitoring=True,
            overlay=overlay,
            monitoring_thread=worker,
        )
        view = object.__new__(RatHelperView)
        view.region = region
        view._save_cache = lambda: None
        view._owns_audio_service = False
        view._owns_screen_capture = False

        view.shutdown()

        self.assertTrue(region._stop_event.is_set())
        self.assertFalse(region.is_monitoring)
        self.assertEqual(worker.stop_calls, 1)
        self.assertEqual(worker.timeout, 5.0)


if __name__ == "__main__":
    unittest.main()
