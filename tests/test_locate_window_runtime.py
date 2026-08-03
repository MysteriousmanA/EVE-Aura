from __future__ import annotations

import unittest

from eve_aura.modules.locate_window.qt.runtime_host import QtRuntimeHost


class _Root:
    def __init__(self, events=None) -> None:
        self.events = events if events is not None else []
        self.scheduled = []
        self.cancelled = []

    def after(self, delay, callback):
        callback_id = f"after-{len(self.scheduled) + 1}"
        self.scheduled.append((callback_id, delay, callback))
        return callback_id

    def after_cancel(self, callback_id) -> None:
        self.cancelled.append(callback_id)
        self.events.append("cancel")


class _QtApp:
    def __init__(self) -> None:
        self.process_calls = 0
        self.name = None
        self.style = None

    def setApplicationName(self, name) -> None:
        self.name = name

    def setStyle(self, style) -> None:
        self.style = style

    def processEvents(self) -> None:
        self.process_calls += 1


class _Log:
    def __init__(self) -> None:
        self.exceptions = []

    def info(self, *_args) -> None:
        pass

    def exception(self, *args) -> None:
        self.exceptions.append(args)


class _MessagePump:
    def __init__(self, events, name) -> None:
        self.events = events
        self.name = name

    def dispose(self) -> None:
        self.events.append(self.name)


class QtRuntimeHostTests(unittest.TestCase):
    def test_initialization_and_pump_start_are_idempotent(self) -> None:
        root = _Root()
        app = _QtApp()
        clock_values = iter((1.0, 1.01))
        host = QtRuntimeHost(
            root,
            _Log(),
            qt_app_factory=lambda: app,
            clock=lambda: next(clock_values),
        )

        self.assertIs(host.ensure_initialized(), app)
        host.start_pump()
        host.start_pump()

        self.assertEqual(app.name, "EVE-Aura")
        self.assertEqual(app.style, "Fusion")
        self.assertEqual(app.process_calls, 1)
        self.assertEqual(root.scheduled[0][1], 80)

    def test_slow_qt_processing_uses_longer_delay(self) -> None:
        root = _Root()
        app = _QtApp()
        clock_values = iter((1.0, 1.04))
        host = QtRuntimeHost(
            root,
            _Log(),
            qt_app_factory=lambda: app,
            clock=lambda: next(clock_values),
        )

        host.start_pump()

        self.assertEqual(root.scheduled[0][1], 200)

    def test_qt_processing_failure_is_logged_and_rescheduled(self) -> None:
        class _FailingQtApp(_QtApp):
            def processEvents(self) -> None:
                raise RuntimeError("Qt failure")

        root = _Root()
        log = _Log()
        host = QtRuntimeHost(
            root,
            log,
            qt_app_factory=_FailingQtApp,
            clock=lambda: 1.0,
        )

        host.start_pump()

        self.assertEqual(root.scheduled[0][1], 200)
        self.assertEqual(len(log.exceptions), 1)

    def test_shutdown_releases_owned_resources_once_in_reverse_order(self) -> None:
        events = []
        root = _Root(events)
        app = _QtApp()
        host = QtRuntimeHost(
            root,
            _Log(),
            qt_app_factory=lambda: app,
            shared_start=lambda: events.append("shared-start"),
            shared_stop=lambda: events.append("shared-stop"),
            windows_close=lambda: events.append("windows"),
            clock=lambda: 1.0,
        )
        host.ensure_shared_initialized()
        host.register_message_pump(_MessagePump(events, "first"))
        host.register_message_pump(_MessagePump(events, "second"))
        host.start_pump()

        host.shutdown()
        host.shutdown()

        self.assertEqual(
            events,
            [
                "shared-start",
                "cancel",
                "second",
                "first",
                "windows",
                "shared-stop",
            ],
        )
        self.assertFalse(host.pump_running)


if __name__ == "__main__":
    unittest.main()
