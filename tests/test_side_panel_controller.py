from __future__ import annotations

import unittest

from PyQt5.QtCore import Qt

from eve_aura.modules.locate_window.qt.side_panel_controller import SidePanelController


class _Panel:
    def __init__(self):
        self.calls = []

    def setParent(self, owner):
        self.calls.append(("parent", owner))

    def setWindowFlags(self, flags):
        self.calls.append(("flags", flags))

    def show(self):
        self.calls.append(("show",))

    def close(self):
        self.calls.append(("close",))


class SidePanelControllerTests(unittest.TestCase):
    def test_show_replaces_existing_panel_and_configures_new_panel(self):
        owner = object()
        first = _Panel()
        second = _Panel()
        controller = SidePanelController(owner)

        controller.show(first)
        controller.show(second)

        self.assertEqual(first.calls[-1], ("close",))
        self.assertEqual(second.calls[0], ("parent", owner))
        self.assertEqual(
            second.calls[1],
            ("flags", Qt.Dialog | Qt.WindowStaysOnTopHint),
        )
        self.assertEqual(second.calls[2], ("show",))
        self.assertTrue(controller.is_open)

    def test_close_is_idempotent(self):
        panel = _Panel()
        controller = SidePanelController(object())
        controller.show(panel)

        controller.close()
        controller.close()

        self.assertEqual(panel.calls.count(("close",)), 1)
        self.assertFalse(controller.is_open)


if __name__ == "__main__":
    unittest.main()
