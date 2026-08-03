from __future__ import annotations

import unittest

from eve_aura.modules.locate_window.replica_window_factory import ReplicaWindowFactory


class _Runtime:
    def __init__(self):
        self.calls = []

    def ensure_shared_initialized(self):
        self.calls.append("shared")

    def start_pump(self):
        self.calls.append("pump")

    def register_message_pump(self, message_pump):
        self.calls.append(("register", message_pump))


class _Registry:
    def __init__(self):
        self.windows = []

    @property
    def count(self):
        return len(self.windows)

    def add(self, window):
        self.windows.append(window)

    def remove(self, window):
        if window in self.windows:
            self.windows.remove(window)


class _Window:
    def __init__(self, *, use_hotkeys):
        self.use_hotkeys = use_hotkeys
        self.calls = []

    def show(self):
        self.calls.append("show")

    def close(self):
        self.calls.append("close")


class _MenuManager:
    def __init__(self, window):
        self.window = window

    def set_cache_service(self, cache):
        self.cache = cache


class _MessagePump:
    instances = []

    def __init__(self, window, *, enable_hotkeys):
        self.window = window
        self.enable_hotkeys = enable_hotkeys
        self.calls = []
        self.__class__.instances.append(self)

    def initialize(self):
        self.calls.append("initialize")

    def dispose(self):
        self.calls.append("dispose")


class ReplicaWindowFactoryTests(unittest.TestCase):
    def setUp(self):
        _MessagePump.instances.clear()
        self.runtime = _Runtime()
        self.registry = _Registry()
        self.factory = ReplicaWindowFactory(
            self.runtime,
            window_class=_Window,
            menu_manager_class=_MenuManager,
            message_pump_class=_MessagePump,
            registry=self.registry,
            cache_service=object(),
        )

    def test_create_wires_configures_shows_and_registers_window(self):
        configured = []

        window = self.factory.create(
            use_hotkeys=True,
            configure=lambda item: configured.append(item),
        )

        self.assertEqual(configured, [window])
        self.assertEqual(window.calls, ["show"])
        self.assertEqual(self.registry.windows, [window])
        self.assertTrue(window._window_list_manager.cache is not None)
        pump = _MessagePump.instances[0]
        self.assertEqual(pump.calls, ["initialize"])
        self.assertIn(("register", pump), self.runtime.calls)

    def test_configuration_failure_disposes_partial_resources(self):
        def fail(_window):
            raise RuntimeError("configuration failed")

        with self.assertRaisesRegex(RuntimeError, "configuration failed"):
            self.factory.create(use_hotkeys=False, configure=fail)

        window = _MessagePump.instances[0].window
        self.assertEqual(self.registry.windows, [])
        self.assertEqual(_MessagePump.instances[0].calls, ["initialize", "dispose"])
        self.assertEqual(window.calls, ["close"])


if __name__ == "__main__":
    unittest.main()
