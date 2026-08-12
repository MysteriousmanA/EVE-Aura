from __future__ import annotations

import unittest
from unittest.mock import Mock, patch

from eve_aura.modules.multi_window.config import CycleGroup
from eve_aura.modules.multi_window.runtime import (
    ACTIVE_STATE_INTERVAL_MS,
    WINDOW_SCAN_INTERVAL_MS,
    MultiWindowRuntime,
)


class FakeRoot:
    def __init__(self) -> None:
        self.callbacks: dict[str, object] = {}
        self.cancelled: list[str] = []
        self._next = 0

    def after(self, _delay: int, callback):
        self._next += 1
        key = f"after-{self._next}"
        self.callbacks[key] = callback
        return key

    def after_cancel(self, key: str) -> None:
        self.cancelled.append(key)
        self.callbacks.pop(key, None)


class FakeConfigManager:
    def __init__(self, data=None) -> None:
        self.data = data or {}
        self.saved = []

    def all(self, namespace: str):
        return dict(self.data)

    def save(self, namespace: str, data: dict) -> bool:
        self.saved.append((namespace, data))
        return True


class MultiWindowRuntimeTests(unittest.TestCase):
    @patch("eve_aura.modules.multi_window.runtime.load_legacy_profile", return_value=None)
    def test_stop_is_idempotent_and_cancels_owned_timer(self, _legacy) -> None:
        root = FakeRoot()
        manager = FakeConfigManager({"ThumbnailRefreshPeriod": 500})
        runtime = MultiWindowRuntime(root, manager, Mock())
        fake_thumbnails = Mock()
        fake_hotkeys = Mock()
        runtime._running = True
        runtime._scan_id = "scan"
        runtime._active_state_id = "active"
        runtime._save_id = "save"
        runtime.thumbnails = fake_thumbnails
        runtime.hotkeys = fake_hotkeys

        runtime.stop()
        runtime.stop()

        self.assertEqual(root.cancelled, ["scan", "active", "save"])
        fake_hotkeys.stop.assert_called_once_with()
        fake_thumbnails.close.assert_called_once_with()
        self.assertEqual(len(manager.saved), 1)

    @patch("eve_aura.modules.multi_window.runtime.load_legacy_profile", return_value=None)
    def test_window_scan_always_reschedules_after_five_seconds(self, _legacy) -> None:
        root = FakeRoot()
        runtime = MultiWindowRuntime(root, FakeConfigManager({"ThumbnailRefreshPeriod": 300}), Mock())
        runtime._running = True
        runtime.monitor.scan = Mock(return_value=[])
        runtime.thumbnails = Mock()

        runtime._scan_windows()

        scheduled_id = runtime._scan_id
        self.assertIsNotNone(scheduled_id)
        self.assertEqual(WINDOW_SCAN_INTERVAL_MS, 5000)
        # FakeRoot stores only callbacks, so intercept another scheduling call
        # to assert the exact delay independently of the configured old value.
        root.after = Mock(return_value="next")
        runtime._scan_windows()
        root.after.assert_called_once_with(5000, runtime._scan_windows)

    @patch("eve_aura.modules.multi_window.runtime.load_legacy_profile", return_value=None)
    def test_active_state_reschedules_every_one_hundred_milliseconds(self, _legacy) -> None:
        root = FakeRoot()
        runtime = MultiWindowRuntime(root, FakeConfigManager(), Mock())
        runtime._running = True
        runtime.thumbnails = Mock()
        root.after = Mock(return_value="active-next")

        runtime._refresh_active_state()

        runtime.thumbnails.update_active_state.assert_called_once_with()
        root.after.assert_called_once_with(100, runtime._refresh_active_state)
        self.assertEqual(ACTIVE_STATE_INTERVAL_MS, 100)

    @patch("eve_aura.modules.multi_window.runtime.HotkeyService")
    @patch("eve_aura.modules.multi_window.runtime.load_legacy_profile", return_value=None)
    def test_hotkey_service_exists_only_while_bindings_exist(self, _legacy, service_class) -> None:
        runtime = MultiWindowRuntime(FakeRoot(), FakeConfigManager(), Mock())
        runtime._refresh_hotkeys()
        service_class.assert_not_called()

        runtime.config.cycle_groups = [CycleGroup("group", ["Ctrl+F1"], [], {})]
        runtime._refresh_hotkeys()
        service = service_class.return_value
        service.replace.assert_called_once()
        self.assertIs(runtime.hotkeys, service)

        runtime.config.cycle_groups.clear()
        runtime._refresh_hotkeys()
        service.stop.assert_called_once_with()
        self.assertIsNone(runtime.hotkeys)


if __name__ == "__main__":
    unittest.main()
