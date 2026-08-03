from __future__ import annotations

import importlib
import unittest
from pathlib import Path
from unittest import mock

from eve_aura.modules.rat_helper.app import RatHelperApp
from eve_aura.modules.ui_enhancement.app import UIEnhancementApp
from eve_aura.modules.ui_enhancement.ui.view import UIEnhancementView


class _Recorder:
    def __init__(self, events, name) -> None:
        self.events = events
        self.name = name

    def shutdown(self) -> None:
        self.events.append(self.name)

    def flush(self) -> None:
        self.events.append(self.name)

    def close(self) -> None:
        self.events.append(self.name)

    def destroy(self) -> None:
        self.events.append(self.name)


class StandaloneEntryTests(unittest.TestCase):
    def test_supported_modules_export_callable_main(self) -> None:
        modules = (
            "eve_aura.modules.local_alert.app",
            "eve_aura.modules.rat_helper.app",
            "eve_aura.modules.esc_timing.app",
            "eve_aura.modules.ui_enhancement.app",
        )

        for module_name in modules:
            module = importlib.import_module(module_name)
            self.assertTrue(callable(getattr(module, "main", None)), module_name)

    def test_obsolete_tab_builders_and_settings_forwarder_are_removed(self) -> None:
        root = Path(__file__).resolve().parents[1] / "src" / "eve_aura" / "modules"
        source = "\n".join(
            path.read_text(encoding="utf-8") for path in root.rglob("*.py")
        )

        self.assertNotIn("build_timing_tab", source)
        self.assertNotIn("build_rathelper_tab", source)
        self.assertNotIn("build_ui_enhancement_tab", source)
        self.assertNotIn("build_settings_tab", source)
        self.assertFalse((root / "settings" / "app.py").exists())
        self.assertFalse((root / "local_alert" / "ui" / "utils.py").exists())
        self.assertFalse(
            (root / "local_alert" / "services" / "image_processor.py").exists()
        )
        self.assertFalse((root / "local_alert" / "services" / "audio.py").exists())
        self.assertFalse((root / "local_alert" / "ui" / "fonts.py").exists())
        self.assertFalse((root / "rat_helper" / "services" / "audio.py").exists())

    def test_ui_enhancement_standalone_close_releases_owned_resources_once(self) -> None:
        events = []
        app = object.__new__(UIEnhancementApp)
        app._closed = False
        app.view = _Recorder(events, "view")
        app.config_manager = _Recorder(events, "config")
        app.screen_capture = _Recorder(events, "capture")
        app.root = _Recorder(events, "root")

        app._close()
        app._close()

        self.assertEqual(events, ["view", "config", "capture", "root"])

    def test_ui_enhancement_view_shutdown_destroys_overlays_once(self) -> None:
        events = []
        view = object.__new__(UIEnhancementView)
        view._closed = False
        view.overlay_windows = [
            _Recorder(events, "first"),
            _Recorder(events, "second"),
        ]

        view.shutdown()
        view.shutdown()

        self.assertEqual(events, ["first", "second"])
        self.assertEqual(view.overlay_windows, [])

    def test_rat_helper_standalone_close_stops_view_and_region_pool_once(self) -> None:
        events = []
        app = object.__new__(RatHelperApp)
        app._closed = False
        app.view = _Recorder(events, "view")
        app.root = _Recorder(events, "root")

        with mock.patch(
            "eve_aura.modules.rat_helper.services.region_worker.shutdown_region_pool",
            side_effect=lambda **_kwargs: events.append("pool") or True,
        ):
            app.close()
            app.close()

        self.assertEqual(events, ["view", "pool", "root"])


if __name__ == "__main__":
    unittest.main()
