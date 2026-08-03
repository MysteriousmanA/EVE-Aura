"""Managed worker pool adapter for rat-helper monitoring regions."""

from __future__ import annotations

import logging
import os
import threading
from typing import TYPE_CHECKING, Optional

from eve_aura.services.concurrency import ManagedThreadPool

if TYPE_CHECKING:
    from .monitor_region import MonitorRegion

log = logging.getLogger("eve_aura.rat_helper.region_worker")

_MAX_REGIONS = max(1, os.cpu_count() or 1)
_REGION_POOL = ManagedThreadPool(max_workers=_MAX_REGIONS, name="rat-helper")


def shutdown_region_pool(wait: bool = True, timeout: float = 5.0) -> bool:
    return _REGION_POOL.shutdown(wait=wait, timeout=timeout)


def region_pool_active_count() -> int:
    return _REGION_POOL.active_count


class PoolWorker:
    """Thread-like adapter that runs a region loop on the shared pool."""

    def __init__(self, region: "MonitorRegion", name: str) -> None:
        self._region = region
        self.name = name
        self._loop_done = threading.Event()
        self._loop_started = threading.Event()
        self._last_error: Optional[BaseException] = None
        self._started = False
        self._stopped = False

    def start(self) -> bool:
        if self._started:
            return False
        self._loop_done.clear()
        self._loop_started.clear()
        self._started = True
        try:
            accepted = _REGION_POOL.submit(self.name, self._run)
        except BaseException as exc:
            self._last_error = exc
            self._loop_done.set()
            log.exception("Failed to submit PoolWorker %s", self.name)
            return False
        if not accepted:
            self._last_error = RuntimeError("region worker pool is shut down")
            self._loop_done.set()
            return False
        self._loop_started.wait(timeout=0.5)
        return True

    def stop(self, timeout: float = 5.0) -> bool:
        if self._stopped:
            return True
        self._stopped = True
        with self._region._state_lock:
            self._region.is_monitoring = False
        self._region._stop_event.set()
        stopped = self._loop_done.wait(timeout=timeout)
        if not stopped:
            log.warning(
                "PoolWorker %s did not stop within %.1fs",
                self.name,
                timeout,
            )
        return stopped

    def is_alive(self) -> bool:
        return self._started and not self._loop_done.is_set()

    @property
    def last_error(self) -> Optional[BaseException]:
        return self._last_error

    def _run(self) -> None:
        self._loop_started.set()
        try:
            self._region.monitoring_loop()
        except BaseException as exc:
            self._last_error = exc
            log.exception("PoolWorker %s crashed", self.name)
        finally:
            self._loop_done.set()
