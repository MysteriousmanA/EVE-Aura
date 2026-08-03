from __future__ import annotations

import unittest
import types

from eve_aura.core.events import EventBus, Events
from eve_aura.core.module_base import BaseModule, ModuleManifest
from eve_aura.core.module_host import ModuleHost
from eve_aura.core.shell import ApplicationShell


class _ConfigManager:
    def all(self, namespace: str) -> dict:
        if namespace != "settings":
            raise AssertionError(f"unexpected namespace: {namespace}")
        return {"auto_start_alert": True}


class _Registry:
    def __init__(self, modules) -> None:
        self._modules = modules

    def get_all_instances(self):
        return list(self._modules)


class _Log:
    def __init__(self) -> None:
        self.failures: list[str] = []

    def exception(self, message: str, module_id: str) -> None:
        self.failures.append(message % module_id)

    def info(self, *_args) -> None:
        pass


class _RecordingModule:
    def __init__(self, module_id: str, *, fail: bool = False) -> None:
        self.module_id = module_id
        self.fail = fail
        self.received_settings: list[dict] = []

    def on_app_ready(self, settings) -> None:
        self.received_settings.append(settings)
        if self.fail:
            raise RuntimeError("simulated module startup failure")


class _ClosableModule(BaseModule):
    manifest = ModuleManifest("closable", "Closable")

    def __init__(self, events=None, name="module", fail=False) -> None:
        super().__init__()
        self.events = events if events is not None else []
        self.name = name
        self.fail = fail
        self.close_calls = 0

    def install(self, shell) -> None:
        self._shell = shell

    def create_view(self, parent):
        return parent

    def on_app_closing(self) -> None:
        self.close_calls += 1
        self.events.append(self.name)
        if self.fail:
            raise RuntimeError("simulated close failure")


class _ShutdownResource:
    def __init__(self, events, name, fail=False) -> None:
        self.events = events
        self.name = name
        self.fail = fail

    def _record(self) -> None:
        self.events.append(self.name)
        if self.fail:
            raise RuntimeError(f"{self.name} failed")

    def flush(self) -> None:
        self._record()

    def close(self) -> None:
        self._record()

    def shutdown(self, **_kwargs) -> None:
        self._record()

    def stop(self) -> None:
        self._record()

    def destroy(self) -> None:
        self._record()


class ModuleReadyLifecycleTests(unittest.TestCase):
    def _host(self, modules, log=None) -> ModuleHost:
        shell = types.SimpleNamespace(
            config_manager=_ConfigManager(),
            log=log or _Log(),
            event_bus=EventBus(),
        )
        return ModuleHost(shell, object(), registry=_Registry(modules))

    def test_host_notifies_modules_only_through_lifecycle_interface(self) -> None:
        first = _RecordingModule("first")
        second = _RecordingModule("second")
        host = self._host([first, second])

        host.notify_modules_app_ready()

        expected = [{"auto_start_alert": True}]
        self.assertEqual(first.received_settings, expected)
        self.assertEqual(second.received_settings, expected)

    def test_one_module_failure_does_not_block_later_modules(self) -> None:
        failing = _RecordingModule("failing", fail=True)
        healthy = _RecordingModule("healthy")
        log = _Log()
        host = self._host([failing, healthy], log)

        host.notify_modules_app_ready()

        self.assertEqual(healthy.received_settings, [{"auto_start_alert": True}])
        self.assertEqual(log.failures, ["Module failing failed during app-ready hook"])


class ModuleShutdownLifecycleTests(unittest.TestCase):
    def test_module_close_hook_runs_once_even_after_failure(self) -> None:
        module = _ClosableModule(fail=True)

        with self.assertRaises(RuntimeError):
            module._close_once()

        self.assertFalse(module._close_once())
        self.assertEqual(module.close_calls, 1)

    def test_shell_shutdown_is_reverse_order_resilient_and_idempotent(self) -> None:
        events = []
        first = _ClosableModule(events, "first")
        second = _ClosableModule(events, "second", fail=True)
        shell = object.__new__(ApplicationShell)
        shell._closing = False
        shell._tray_icon = _ShutdownResource(events, "tray")
        shell.log = _Log()
        shell.event_bus = EventBus()
        shell.event_bus.subscribe(Events.APP_CLOSING, lambda: events.append("event"))
        shell.config_manager = _ShutdownResource(events, "config")
        shell.module_host = ModuleHost(
            shell,
            object(),
            registry=_Registry([first, second]),
        )
        shell.screen_capture = _ShutdownResource(events, "screen", fail=True)
        shell.audio_service = _ShutdownResource(events, "audio")
        shell.process_pool = _ShutdownResource(events, "pool")
        shell.root = _ShutdownResource(events, "root")

        shell.request_shutdown()
        shell.request_shutdown(force=True)

        self.assertEqual(
            events,
            [
                "event",
                "config",
                "second",
                "first",
                "screen",
                "audio",
                "pool",
                "tray",
                "root",
            ],
        )
        self.assertEqual(second.close_calls, 1)
        self.assertEqual(first.close_calls, 1)

    def test_owned_subscription_is_removed_when_close_hook_fails(self) -> None:
        bus = EventBus()
        received = []
        module = _ClosableModule(fail=True)
        module._shell = types.SimpleNamespace(event_bus=bus)
        module.subscribe_event("owned", lambda: received.append("called"))

        with self.assertRaises(RuntimeError):
            module._close_once()
        bus.publish("owned")

        self.assertEqual(received, [])
        self.assertNotIn("owned", bus._subscribers)


if __name__ == "__main__":
    unittest.main()
