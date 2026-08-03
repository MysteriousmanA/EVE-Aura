from __future__ import annotations

import threading
import types
import unittest
from unittest import mock

from eve_aura.modules.rat_helper.services.region_worker import PoolWorker


class _ImmediatePool:
    def submit(self, _name, callback) -> bool:
        callback()
        return True


class _ClosedPool:
    def submit(self, _name, _callback) -> bool:
        return False


class _FailingPool:
    def submit(self, _name, _callback) -> bool:
        raise RuntimeError("submit failed")


class RegionWorkerTests(unittest.TestCase):
    def test_worker_records_loop_failure_and_finishes(self) -> None:
        error = RuntimeError("loop failed")

        def fail() -> None:
            raise error

        region = types.SimpleNamespace(
            _state_lock=threading.Lock(),
            _stop_event=threading.Event(),
            is_monitoring=True,
            monitoring_loop=fail,
        )
        worker = PoolWorker(region, "test-region")

        with mock.patch(
            "eve_aura.modules.rat_helper.services.region_worker._REGION_POOL",
            _ImmediatePool(),
        ), mock.patch(
            "eve_aura.modules.rat_helper.services.region_worker.log.exception"
        ):
            self.assertTrue(worker.start())

        self.assertFalse(worker.is_alive())
        self.assertIs(worker.last_error, error)

    def test_worker_reports_when_pool_rejects_submission(self) -> None:
        region = types.SimpleNamespace(
            _state_lock=threading.Lock(),
            _stop_event=threading.Event(),
            is_monitoring=True,
            monitoring_loop=lambda: None,
        )
        worker = PoolWorker(region, "test-region")

        with mock.patch(
            "eve_aura.modules.rat_helper.services.region_worker._REGION_POOL",
            _ClosedPool(),
        ):
            self.assertFalse(worker.start())

        self.assertFalse(worker.is_alive())
        self.assertIsInstance(worker.last_error, RuntimeError)

    def test_worker_records_submission_failure(self) -> None:
        region = types.SimpleNamespace(
            _state_lock=threading.Lock(),
            _stop_event=threading.Event(),
            is_monitoring=True,
            monitoring_loop=lambda: None,
        )
        worker = PoolWorker(region, "test-region")

        with mock.patch(
            "eve_aura.modules.rat_helper.services.region_worker._REGION_POOL",
            _FailingPool(),
        ), mock.patch(
            "eve_aura.modules.rat_helper.services.region_worker.log.exception"
        ):
            self.assertFalse(worker.start())

        self.assertFalse(worker.is_alive())
        self.assertIsInstance(worker.last_error, RuntimeError)


if __name__ == "__main__":
    unittest.main()
