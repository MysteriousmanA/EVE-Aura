from __future__ import annotations

import unittest

from PyQt5.QtCore import QPoint, QRect, Qt

from eve_aura.modules.locate_window.qt.black_resize_controller import (
    BlackResizeController,
    hit_test_edge,
)


class _Window:
    def __init__(self, geometry=QRect(10, 10, 100, 80)):
        self._geometry = QRect(geometry)
        self.geometry_calls = []
        self.cursor_calls = []

    def geometry(self):
        return QRect(self._geometry)

    def setGeometry(self, x, y, width, height):
        self._geometry = QRect(x, y, width, height)
        self.geometry_calls.append((x, y, width, height))

    def setCursor(self, cursor):
        self.cursor_calls.append(("set", cursor))

    def unsetCursor(self):
        self.cursor_calls.append(("unset",))


class _Panel:
    def __init__(self):
        self._rect = QRect(0, 0, 100, 80)

    def rect(self):
        return QRect(self._rect)

    def mapFromGlobal(self, point):
        return point


class _Event:
    def __init__(self, point, button=Qt.LeftButton):
        self._point = point
        self._button = button

    def button(self):
        return self._button

    def globalPos(self):
        return self._point


class BlackResizeControllerTests(unittest.TestCase):
    def test_hit_test_recognizes_all_edges_and_center(self):
        rect = QRect(0, 0, 100, 80)
        cases = {
            (0, 0): "nw",
            (50, 0): "n",
            (99, 0): "ne",
            (0, 40): "w",
            (99, 40): "e",
            (0, 79): "sw",
            (50, 79): "s",
            (99, 79): "se",
            (50, 40): "",
        }
        for point, expected in cases.items():
            self.assertEqual(hit_test_edge(rect, QPoint(*point)), expected)

    def test_begin_requires_black_mode_and_an_edge(self):
        controller = BlackResizeController(_Window(), _Panel())

        self.assertFalse(controller.begin(_Event(QPoint(99, 40)), black_mode=False))
        self.assertFalse(controller.begin(_Event(QPoint(50, 40)), black_mode=True))
        self.assertFalse(controller.active)

    def test_west_resize_enforces_minimum_width_and_finishes(self):
        window = _Window()
        controller = BlackResizeController(
            window,
            _Panel(),
            screen_geometry=lambda _owner: QRect(0, 0, 500, 400),
        )
        self.assertTrue(controller.begin(_Event(QPoint(0, 40)), black_mode=True))

        controller.apply(QPoint(200, 40))

        self.assertEqual(window.geometry_calls[-1], (70, 10, 40, 80))
        self.assertTrue(controller.finish())
        self.assertFalse(controller.active)
        self.assertEqual(window.cursor_calls[-1], ("unset",))

    def test_resize_is_constrained_to_available_screen(self):
        window = _Window(QRect(250, 100, 50, 50))
        panel = _Panel()
        controller = BlackResizeController(
            window,
            panel,
            screen_geometry=lambda _owner: QRect(0, 0, 300, 200),
        )
        self.assertTrue(controller.begin(_Event(QPoint(99, 40)), black_mode=True))

        controller.apply(QPoint(199, 40))

        x, y, width, height = window.geometry_calls[-1]
        self.assertGreaterEqual(x, 0)
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(x + width, 299)
        self.assertLessEqual(y + height, 199)


if __name__ == "__main__":
    unittest.main()
