from __future__ import annotations

import unittest
from unittest.mock import patch

from eve_aura.modules.multi_window import win32
from eve_aura.modules.multi_window.processes import ProcessMonitor


class ProcessMonitorCacheTests(unittest.TestCase):
    @patch("eve_aura.modules.multi_window.processes.win32.process_executable")
    @patch("eve_aura.modules.multi_window.processes.win32.enumerate_windows")
    def test_process_name_is_queried_once_per_visible_pid(self, enumerate_windows, process_executable) -> None:
        enumerate_windows.return_value = [win32.WindowInfo(10, 42, "EVE - Alpha")]
        process_executable.return_value = r"C:\Games\EVE\exefile.exe"
        monitor = ProcessMonitor()

        self.assertEqual(len(monitor.scan()), 1)
        self.assertEqual(len(monitor.scan()), 1)

        enumerate_windows.assert_called_with(resolve_executables=False)
        process_executable.assert_called_once_with(42)

    @patch("eve_aura.modules.multi_window.processes.win32.process_executable")
    @patch("eve_aura.modules.multi_window.processes.win32.enumerate_windows")
    def test_pid_cache_is_removed_after_process_disappears(self, enumerate_windows, process_executable) -> None:
        window = win32.WindowInfo(10, 42, "EVE - Alpha")
        enumerate_windows.side_effect = [[window], [], [window]]
        process_executable.return_value = r"C:\Games\EVE\exefile.exe"
        monitor = ProcessMonitor()

        monitor.scan()
        monitor.scan()
        monitor.scan()

        self.assertEqual(process_executable.call_count, 2)


if __name__ == "__main__":
    unittest.main()
