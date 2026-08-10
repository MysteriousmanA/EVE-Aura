from __future__ import annotations

import unittest
from unittest import mock

from eve_aura.core import app as core_app
from eve_aura.core.shell import ApplicationShell
from eve_aura.core.single_instance import (
    ERROR_ALREADY_EXISTS,
    WAIT_OBJECT_0,
    SingleInstanceGuard,
)


class _FakeKernel32:
    def __init__(self, *, last_error=0, mutex_handle=22, wait_result=258):
        self.last_error = last_error
        self.mutex_handle = mutex_handle
        self.wait_result = wait_result
        self.signaled = []
        self.closed = []

    def CreateEventW(self, *_args):
        return 11

    def CreateMutexW(self, *_args):
        return self.mutex_handle

    def GetLastError(self):
        return self.last_error

    def SetEvent(self, handle):
        self.signaled.append(handle)
        return True

    def WaitForSingleObject(self, _handle, _timeout):
        return self.wait_result

    def CloseHandle(self, handle):
        self.closed.append(handle)
        return True


class _FakeRoot:
    def __init__(self):
        self.calls = []

    def after(self, *args):
        self.calls.append(("after", *args))
        return "after-id"

    def deiconify(self):
        self.calls.append(("deiconify",))

    def state(self, value):
        self.calls.append(("state", value))

    def lift(self):
        self.calls.append(("lift",))

    def attributes(self, *args):
        self.calls.append(("attributes", *args))

    def focus_force(self):
        self.calls.append(("focus_force",))


class SingleInstanceGuardTests(unittest.TestCase):
    def test_primary_instance_owns_handles_and_consumes_wake_signal(self):
        kernel32 = _FakeKernel32(wait_result=WAIT_OBJECT_0)
        guard = SingleInstanceGuard(platform="nt", kernel32=kernel32)

        self.assertTrue(guard.acquire())
        self.assertTrue(guard.consume_wake_request())
        guard.close()

        self.assertEqual(kernel32.closed, [22, 11])

    def test_secondary_instance_signals_primary_and_releases_its_handles(self):
        kernel32 = _FakeKernel32(last_error=ERROR_ALREADY_EXISTS)
        guard = SingleInstanceGuard(platform="nt", kernel32=kernel32)

        self.assertFalse(guard.acquire())

        self.assertEqual(kernel32.signaled, [11])
        self.assertEqual(kernel32.closed, [22, 11])

    def test_mutex_creation_failure_fails_open_without_leaking_event(self):
        kernel32 = _FakeKernel32(mutex_handle=0)
        guard = SingleInstanceGuard(platform="nt", kernel32=kernel32)

        self.assertTrue(guard.acquire())

        self.assertEqual(kernel32.closed, [11])

    def test_non_windows_platform_is_a_noop(self):
        guard = SingleInstanceGuard(platform="posix")

        self.assertTrue(guard.acquire())
        self.assertFalse(guard.consume_wake_request())


class ShellWakeTests(unittest.TestCase):
    def test_restore_deiconifies_and_temporarily_raises_window(self):
        shell = object.__new__(ApplicationShell)
        shell.root = _FakeRoot()

        shell._restore_main_window()

        self.assertEqual(
            shell.root.calls[:5],
            [
                ("deiconify",),
                ("state", "normal"),
                ("lift",),
                ("attributes", "-topmost", True),
                ("focus_force",),
            ],
        )
        self.assertEqual(shell.root.calls[5][0:2], ("after", 100))

    def test_poll_restores_on_signal_and_schedules_next_poll(self):
        shell = object.__new__(ApplicationShell)
        shell.root = _FakeRoot()
        shell._closing = False
        shell._instance_wake_checker = lambda: True
        restored = []
        shell._restore_main_window = lambda: restored.append(True)

        shell._poll_instance_wake()

        self.assertEqual(restored, [True])
        self.assertEqual(shell.root.calls[0][0:2], ("after", 1000))


class ApplicationEntryTests(unittest.TestCase):
    def test_secondary_instance_exits_before_creating_shell(self):
        guard = mock.MagicMock()
        guard.__enter__.return_value = guard
        guard.acquire.return_value = False

        with mock.patch.object(
            core_app,
            "SingleInstanceGuard",
            return_value=guard,
        ), mock.patch.object(core_app, "ApplicationShell") as shell_class:
            core_app.main()

        shell_class.assert_not_called()


if __name__ == "__main__":
    unittest.main()
