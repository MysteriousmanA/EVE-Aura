from __future__ import annotations

import unittest

from PyQt5.QtCore import QPoint, QSize

from eve_aura.modules.locate_window.qt.region_drawing_controller import (
    RegionDrawingController,
)
from eve_aura.modules.locate_window.qt.thumbnail_mouse_forwarder import (
    ThumbnailMouseForwarder,
)
from eve_aura.modules.locate_window.qt.thumbnail_renderer import (
    DwmThumbnailRenderer,
)


class _DwmThumbnail:
    def __init__(self):
        self.is_valid = False
        self.calls = []

    def register(self, destination, source):
        self.calls.append(("register", destination, source))
        self.is_valid = True

    def unregister(self):
        self.calls.append(("unregister",))
        self.is_valid = False

    def get_source_size(self):
        return (200, 100)

    def update(self, destination, source, **options):
        self.calls.append(("update", destination, source, options))


class _Widget:
    def width(self):
        return 100

    def height(self):
        return 100

    def window(self):
        return self

    def mapTo(self, _window, point):
        return point


class _RegionRenderer:
    thumbnail_size = QSize(100, 100)

    @staticmethod
    def client_to_source(point):
        return (point.x() * 2, point.y() * 2)


class ThumbnailComponentTests(unittest.TestCase):
    def test_renderer_registers_and_centers_dwm_thumbnail(self):
        thumbnail = _DwmThumbnail()
        renderer = DwmThumbnailRenderer(thumbnail)

        renderer.set_source(10, 20)
        renderer.update(_Widget(), drawing=False)

        self.assertEqual(thumbnail.calls[0], ("register", 10, 20))
        update = thumbnail.calls[1]
        self.assertEqual(update[1], (0, 25, 100, 50))
        self.assertEqual(update[2], (0, 0, 200, 100))
        self.assertEqual(update[3]["opacity"], 255)
        self.assertEqual(renderer.client_to_source(QPoint(50, 50)), (100, 50))

    def test_region_drawing_requires_confirmation_only_in_panel_mode(self):
        drawing = RegionDrawingController()
        drawing.require_confirmation = True
        drawing.set_enabled(True)
        drawing.begin(QPoint(10, 20))
        drawing.move(QPoint(40, 60), left_down=True)

        self.assertIsNone(drawing.release())
        self.assertEqual(drawing.confirm(), (QPoint(10, 20), QPoint(40, 60)))

        region = drawing.make_region(*drawing.confirm(), _RegionRenderer())
        self.assertEqual((region.x, region.y, region.width, region.height), (20, 40, 60, 80))

    def test_mouse_forwarder_emits_only_when_enabled_and_rendering(self):
        renderer = DwmThumbnailRenderer(_DwmThumbnail())
        forwarder = ThumbnailMouseForwarder(renderer)
        self.assertIsNone(forwarder.double_click_payload(QPoint(1, 1), 1))

        renderer.set_source(10, 20)
        renderer.thumbnail_size = QSize(100, 50)
        forwarder.enabled = True

        self.assertEqual(
            forwarder.double_click_payload(QPoint(50, 25), 1),
            ((100, 50), 1, True),
        )


if __name__ == "__main__":
    unittest.main()
