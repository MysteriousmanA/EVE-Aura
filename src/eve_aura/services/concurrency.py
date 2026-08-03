"""Unified concurrency management for EVE-Aura.

Provides:
- TaskRunner: managed background thread with start/stop/join lifecycle
- ManagedThreadPool: bounded thread pool for short-lived fire-and-forget tasks
- ProcessPool: managed multiprocessing pool shared across modules

Replaces ad-hoc daemon threads and manual ProcessPoolExecutor
management scattered across modules.
"""

from __future__ import annotations

import concurrent.futures
import logging
import os
import queue
import threading
import time
import uuid
import weakref
from dataclasses import dataclass
from multiprocessing import get_context
from multiprocessing.shared_memory import SharedMemory
from typing import Any, Callable, Optional

import numpy as np

from eve_aura.utils.safe import safe_call

log = logging.getLogger("eve_aura.concurrency")


# ── TaskRunner ──────────────────────────────────────────────────────


class TaskRunner:
    """A daemon thread with structured start/stop/join semantics.

    Usage::

        runner = TaskRunner(target=my_loop, name="monitor")
        runner.start()
        # ... later ...
        runner.stop(timeout=3.0)

    The ``target`` callable receives this TaskRunner instance so it can
    check ``runner.should_run`` in its loop.  ``runner.cancelled`` is a
    shared flag that fire-and-forget tasks spawned from inside the loop
    can observe to bail out early on shutdown.
    """

    def __init__(
        self,
        target: Callable[["TaskRunner"], None],
        name: str = "worker",
    ):
        self.name = name
        self._target = target
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._running = False
        self._lock = threading.Lock()
        self._last_error: Optional[BaseException] = None

    # ── API ────────────────────────────────────────────────────────

    @property
    def running(self) -> bool:
        with self._lock:
            return self._running

    @property
    def should_run(self) -> bool:
        """Check this in your loop to know whether to continue."""
        return not self._stop_event.is_set()

    @property
    def cancelled(self) -> bool:
        """True once ``stop()`` has been requested (sticky flag)."""
        return self._stop_event.is_set()

    @property
    def last_error(self) -> Optional[BaseException]:
        with self._lock:
            return self._last_error

    def start(self) -> bool:
        """Spawn the daemon thread. Returns False if already running."""
        with self._lock:
            if self._running:
                log.warning("TaskRunner %s already running", self.name)
                return False
            self._stop_event.clear()
            self._last_error = None
            self._running = True
            self._thread = threading.Thread(
                target=self._wrap_target,
                name=self.name,
                daemon=True,
            )
            self._thread.start()
            return True

    def stop(self, timeout: float = 3.0) -> bool:
        """Signal stop and wait for the thread to finish.

        Returns True if the thread joined within the timeout.
        """
        with self._lock:
            was_running = self._running
            self._running = False
            self._stop_event.set()

        if was_running and self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
            if self._thread.is_alive():
                log.warning("TaskRunner %s did not stop within %.1fs",
                            self.name, timeout)
                return False
        return True

    def is_alive(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def join(self, timeout: Optional[float] = None) -> None:
        """Join the underlying thread. Does NOT set the stop flag — call
        :meth:`stop` for that. Provided as a drop-in for code that
        previously held a raw ``threading.Thread``.
        """
        if self._thread:
            self._thread.join(timeout=timeout)

    def wait(self, timeout: Optional[float] = None) -> bool:
        """Wait until cancellation or timeout; return True when cancelled."""
        return self._stop_event.wait(timeout)

    # ── internal ───────────────────────────────────────────────────

    def _wrap_target(self) -> None:
        try:
            self._target(self)
        except BaseException as e:  # noqa: BLE001 — capture all for visibility
            with self._lock:
                self._last_error = e
            log.exception("TaskRunner %s crashed", self.name)
        finally:
            with self._lock:
                self._running = False


# ── ManagedThreadPool ──────────────────────────────────────────────


@dataclass
class _PooledTask:
    name: str
    fn: Callable[[], Any]
    cancel_check: Optional[Callable[[], bool]] = None


class ManagedThreadPool:
    """Bounded thread pool for short-lived fire-and-forget tasks.

    Used for one-shot work like audio playback where we want:

    * a hard cap on concurrency (prevents thread storms),
    * a graceful ``shutdown(wait=True)`` path so the process can exit
      cleanly without daemon-kill,
    * the ability to mark tasks as cancellable so they can observe
      shutdown and bail early instead of blocking forever.

    Tasks are submitted via :meth:`submit`.  The worker threads live for
    the entire process lifetime and pull work from an internal queue, so
    there is no per-task thread creation overhead.

    Usage::

        pool = ManagedThreadPool(max_workers=2, name="audio")
        pool.submit("alert", play_alert)
        pool.shutdown(wait=True, timeout=5.0)
    """

    def __init__(self, max_workers: int = 2, name: str = "pool"):
        if max_workers < 1:
            raise ValueError("max_workers must be >= 1")
        self._max_workers = max_workers
        self._name = name
        self._queue: "queue.Queue[Optional[_PooledTask]]" = queue.Queue()
        self._workers: list[threading.Thread] = []
        self._stopping = False
        self._stop_event = threading.Event()
        self._active_tasks = 0
        self._active_lock = threading.Lock()
        self._active_cond = threading.Condition(self._active_lock)
        self._start()

    # ── API ────────────────────────────────────────────────────────

    def submit(
        self,
        name: str,
        fn: Callable[[], Any],
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> bool:
        """Enqueue a task and report whether the pool accepted it."""
        if self._stopping:
            log.debug("ManagedThreadPool[%s] ignoring submit after shutdown: %s",
                      self._name, name)
            return False
        self._queue.put(_PooledTask(name=name, fn=fn, cancel_check=cancel_check))
        return True

    def shutdown(self, wait: bool = True, timeout: float = 5.0) -> bool:
        """Stop accepting work. If ``wait=True``, join all in-flight tasks.

        Returns True if every worker (and every queued task) finished
        within ``timeout`` seconds.
        """
        if self._stopping:
            return True
        self._stopping = True
        self._stop_event.set()
        # send one sentinel per worker
        for _ in self._workers:
            self._queue.put(None)

        if not wait:
            return True

        deadline = time.monotonic() + timeout
        for w in self._workers:
            remaining = max(0.0, deadline - time.monotonic())
            w.join(timeout=remaining)

        joined = all(not w.is_alive() for w in self._workers)
        if not joined:
            log.warning("ManagedThreadPool[%s] did not stop within %.1fs",
                        self._name, timeout)
        return joined

    @property
    def active_count(self) -> int:
        with self._active_lock:
            return self._active_tasks

    def cancelled(self) -> bool:
        """True once shutdown has been requested."""
        return self._stop_event.is_set()

    # ── internal ───────────────────────────────────────────────────

    def _start(self) -> None:
        for i in range(self._max_workers):
            t = threading.Thread(
                target=self._worker_loop,
                name=f"{self._name}-{i}",
                daemon=True,
            )
            t.start()
            self._workers.append(t)

    def _worker_loop(self) -> None:
        while True:
            task = self._queue.get()
            if task is None:
                return
            with self._active_cond:
                self._active_tasks += 1
            try:
                if task.cancel_check is not None and task.cancel_check():
                    log.debug("ManagedThreadPool[%s] skipping cancelled task %s",
                              self._name, task.name)
                    continue
                try:
                    task.fn()
                except Exception:
                    log.exception("ManagedThreadPool[%s] task %s crashed",
                                  self._name, task.name)
            finally:
                with self._active_cond:
                    self._active_tasks -= 1
                    self._active_cond.notify_all()


# ── ProcessPool ─────────────────────────────────────────────────────


class ProcessPool:
    """Managed multiprocessing pool for CPU-bound image processing.

    Usage::

        pool = ProcessPool(max_workers=3)
        future = pool.submit(process_image, args)
        # ...
        pool.shutdown()
    """

    def __init__(self, max_workers: Optional[int] = None):
        if max_workers is None:
            max_workers = min(3, max(1, (os.cpu_count() or 1)))
        self._max_workers = max_workers
        self._executor: Optional[concurrent.futures.ProcessPoolExecutor] = None
        self._lock = threading.Lock()
        # Holds producer-side SharedMemory handles keyed by the in-flight
        # future. We must keep these handles alive until the worker has
        # finished reading, otherwise Windows' resource_tracker unlinks
        # the block and the worker can't re-attach.
        self._shm_handles: dict[int, list[Any]] = {}

    @property
    def executor(self) -> concurrent.futures.ProcessPoolExecutor:
        with self._lock:
            if self._executor is None:
                self._executor = concurrent.futures.ProcessPoolExecutor(
                    max_workers=self._max_workers,
                    mp_context=get_context("spawn"),
                )
            return self._executor

    def submit(self, fn: Callable[..., Any], *args, **kwargs) -> concurrent.futures.Future:
        return self.executor.submit(fn, *args, **kwargs)

    # ── Shared-memory ndarray helpers ───────────────────────────────

    def write_array(self, arr: np.ndarray) -> "tuple[SharedMemory, np.ndarray]":
        """Copy a numpy ndarray into a freshly allocated shared-memory
        block.

        Returns ``(shm, numpy_view)``.  The caller owns both: keep them
        alive until the worker has finished reading, then call
        :meth:`release_array` to ``close()`` and ``unlink()`` the block.
        On Windows the ``multiprocessing.resource_tracker`` will
        auto-unlink the underlying file mapping the moment the producer-
        side ``SharedMemory`` handle is garbage-collected, so the handle
        MUST be retained for the lifetime of the worker future.
        """
        if not isinstance(arr, np.ndarray):
            raise TypeError("write_array requires a numpy ndarray")
        # Ensure contiguous, C-order, well-aligned payload for direct
        # ndarray-from-buffer construction in the worker process.
        if not arr.flags["C_CONTIGUOUS"]:
            arr = np.ascontiguousarray(arr)
        shm = SharedMemory(create=True, size=arr.nbytes)
        # Use a numpy view over the buffer so we hit optimised memcpy.
        dst = np.ndarray(arr.shape, dtype=arr.dtype, buffer=shm.buf)
        dst[...] = arr[...]
        return shm, dst

    @staticmethod
    def read_array(name: str, shape, dtype) -> np.ndarray:
        """Open an existing shared-memory block by name and view it as a
        numpy ndarray.  Safe to call from a worker process — the block
        stays alive until :meth:`release_array` runs in the producer.
        """
        shm = SharedMemory(name=name)
        return np.ndarray(shape, dtype=dtype, buffer=shm.buf)

    @staticmethod
    def release_array(shm: SharedMemory) -> None:
        """Close + unlink a shared-memory block.  Idempotent — silently
        ignores errors if unlink already ran (e.g. via the resource
        tracker on a defunct handle).
        """
        try:
            shm.close()
        except Exception:
            pass
        try:
            shm.unlink()
        except FileNotFoundError:
            pass
        except Exception as e:  # noqa: BLE001 — defensive cleanup
            log.debug("release_array(%s) failed: %s", shm.name, e)

    def submit_array(
        self,
        fn: Callable[..., Any],
        arr: np.ndarray,
        *extra: Any,
        **kwargs: Any,
    ) -> concurrent.futures.Future:
        """Submit a CPU-bound task that consumes one ndarray argument
        via shared memory.  Avoids the per-call pickle of the full
        frame buffer.

        ``fn`` is invoked as ``fn(name, shape, dtype, *extra, **kwargs)``
        and must reconstruct the ndarray via
        :meth:`ProcessPool.read_array(name, shape, dtype)`.

        The producer process keeps the ``SharedMemory`` handle pinned
        for the lifetime of the future and releases it via a
        done-callback (success, failure, or cancellation).
        """
        shm, _view = self.write_array(arr)
        shm_name = shm.name
        shape = arr.shape
        dtype = arr.dtype

        future = self.executor.submit(
            fn, shm_name, shape, dtype, *extra, **kwargs
        )

        # Pin the producer-side handle on the future so Windows'
        # resource_tracker cannot auto-unlink the block before the
        # worker re-attaches.  Keep the handle in a per-future list
        # that the done-callback drains.
        with self._lock:
            self._shm_handles.setdefault(id(future), []).append(shm)

        def _cleanup(_future: concurrent.futures.Future) -> None:
            with self._lock:
                handles = self._shm_handles.pop(id(_future), [])
            for h in handles:
                self.release_array(h)

        future.add_done_callback(_cleanup)
        return future

    def shutdown(self, wait: bool = False) -> None:
        with self._lock:
            if self._executor is not None:
                safe_call(
                    self._executor.shutdown,
                    wait=wait,
                    cancel_futures=not wait,
                )
                self._executor = None
            # Release any leftover producer-side handles.  If we got
            # here mid-flight (wait=False), in-flight workers may still
            # try to read; the resource_tracker will clean up later.
            leftover: list[Any] = []
            for handles in self._shm_handles.values():
                leftover.extend(handles)
            self._shm_handles.clear()
        for h in leftover:
            self.release_array(h)

    def __del__(self):
        self.shutdown(wait=False)
