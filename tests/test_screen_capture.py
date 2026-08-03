from __future__ import annotations

import threading
import types
import unittest
from unittest import mock

import numpy as np

from eve_aura.services.screen_capture import ScreenCapture


class _MssHandle:
    def __init__(self, owner_thread: int) -> None:
        self.owner_thread = owner_thread
        self.closed = False
        self.monitors = [
            {"left": 0, "top": 0, "width": 200, "height": 100},
            {"left": 0, "top": 0, "width": 100, "height": 100},
            {"left": 100, "top": 0, "width": 100, "height": 100},
        ]

    def grab(self, _monitor):
        if threading.get_ident() != self.owner_thread:
            raise AssertionError("MSS handle crossed thread boundaries")
        return np.array([[[10, 20, 30, 255]]], dtype=np.uint8)

    def close(self) -> None:
        self.closed = True


class _MssFactory:
    def __init__(self) -> None:
        self.handles: list[_MssHandle] = []

    def mss(self):
        handle = _MssHandle(threading.get_ident())
        self.handles.append(handle)
        return handle


class ScreenCaptureTests(unittest.TestCase):
    def test_each_worker_thread_gets_its_own_mss_handle(self) -> None:
        factory = _MssFactory()
        service = ScreenCapture()
        frames = []
        barrier = threading.Barrier(2)

        def capture() -> None:
            barrier.wait()
            frames.append(service.grab(0, 0, 1, 1))
            service.close_current_thread()

        with mock.patch("eve_aura.services.screen_capture._MSS_AVAILABLE", True), mock.patch(
            "eve_aura.services.screen_capture._mss_lib", factory
        ):
            workers = [threading.Thread(target=capture) for _ in range(2)]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join()

        self.assertEqual(len(factory.handles), 2)
        self.assertNotEqual(factory.handles[0].owner_thread, factory.handles[1].owner_thread)
        self.assertTrue(all(handle.closed for handle in factory.handles))
        self.assertTrue(all(frame.tolist() == [[[10, 20, 30]]] for frame in frames))

    def test_pyautogui_fallback_converts_rgb_to_bgr(self) -> None:
        screenshot = np.array([[[1, 2, 3]]], dtype=np.uint8)
        pyautogui = types.SimpleNamespace(screenshot=lambda **_kwargs: screenshot)
        service = ScreenCapture()

        with mock.patch("eve_aura.services.screen_capture._MSS_AVAILABLE", False), mock.patch.dict(
            "sys.modules", {"pyautogui": pyautogui}
        ):
            frame = service.grab(0, 0, 1, 1)

        self.assertEqual(frame.tolist(), [[[3, 2, 1]]])

    def test_broken_mss_handle_is_not_retried_on_every_capture(self) -> None:
        class BrokenHandle(_MssHandle):
            def grab(self, _monitor):
                raise OSError("capture handle failed")

        factory = _MssFactory()
        factory.mss = lambda: factory.handles.append(
            BrokenHandle(threading.get_ident())
        ) or factory.handles[-1]
        screenshot = np.array([[[1, 2, 3]]], dtype=np.uint8)
        pyautogui = types.SimpleNamespace(screenshot=lambda **_kwargs: screenshot)
        service = ScreenCapture()

        with mock.patch("eve_aura.services.screen_capture._MSS_AVAILABLE", True), mock.patch(
            "eve_aura.services.screen_capture._mss_lib", factory
        ), mock.patch.dict("sys.modules", {"pyautogui": pyautogui}):
            self.assertIsNotNone(service.grab(0, 0, 1, 1))
            self.assertIsNotNone(service.grab(0, 0, 1, 1))

        self.assertEqual(len(factory.handles), 1)
        self.assertTrue(factory.handles[0].closed)

    def test_invalid_region_is_rejected(self) -> None:
        service = ScreenCapture()
        self.assertIsNone(service.grab(0, 0, 0, 10))
        self.assertIsNone(service.grab(0, 0, 10, -1))

    def test_monitor_enumeration_excludes_virtual_desktop_entry(self) -> None:
        factory = _MssFactory()
        service = ScreenCapture()
        with mock.patch("eve_aura.services.screen_capture._MSS_AVAILABLE", True), mock.patch(
            "eve_aura.services.screen_capture._mss_lib", factory
        ):
            monitors = service.get_monitors()
            service.close_current_thread()

        self.assertEqual(len(monitors), 2)


if __name__ == "__main__":
    unittest.main()
