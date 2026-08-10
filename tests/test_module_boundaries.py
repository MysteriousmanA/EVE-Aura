from __future__ import annotations

import inspect
import types
import unittest
from pathlib import Path

import cv2
import numpy as np

from eve_aura.modules.local_alert.app import GameAlertSystem
from eve_aura.modules.local_alert.services.monitoring import _run_red_detection
from eve_aura.modules.rat_helper.app import RatHelperView
from eve_aura.modules.rat_helper.services.monitor_region import _run_digit_detection


class ModuleBoundaryTests(unittest.TestCase):
    def test_locate_window_module_delegates_preset_workflow(self) -> None:
        module_path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "eve_aura"
            / "modules"
            / "locate_window"
            / "module.py"
        )
        source = module_path.read_text(encoding="utf-8")

        self.assertIn("PresetController", source)
        self.assertNotIn("_show_preset_selection_dialog", source)
        self.assertLess(len(source.splitlines()), 350)

    def test_locate_window_uses_factory_and_window_controllers(self) -> None:
        locate_root = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "eve_aura"
            / "modules"
            / "locate_window"
        )
        module_source = (locate_root / "module.py").read_text(encoding="utf-8")
        preset_source = (locate_root / "preset_controller.py").read_text(encoding="utf-8")
        window_source = (locate_root / "qt" / "main_window.py").read_text(
            encoding="utf-8"
        )

        self.assertIn("ReplicaWindowFactory", module_source)
        self.assertNotIn("MainWindow(", module_source)
        self.assertNotIn("MainWindow(", preset_source)
        self.assertIn("BlackResizeController", window_source)
        self.assertIn("SidePanelController", window_source)
        self.assertNotIn("_resize_dir", window_source)
        self.assertLess(len(window_source.splitlines()), 500)

    def test_thumbnail_widget_delegates_rendering_drawing_and_forwarding(self) -> None:
        widget_path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "eve_aura"
            / "modules"
            / "locate_window"
            / "qt"
            / "thumbnail_widget.py"
        )
        source = widget_path.read_text(encoding="utf-8")

        self.assertIn("DwmThumbnailRenderer", source)
        self.assertIn("RegionDrawingController", source)
        self.assertIn("ThumbnailMouseForwarder", source)
        self.assertNotIn("from ..native.dwm import DwmThumbnail", source)
        self.assertNotIn("_require_enter_confirm", source)
        self.assertLess(len(source.splitlines()), 300)

    def test_local_alert_does_not_import_other_feature_modules(self) -> None:
        module_root = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "eve_aura"
            / "modules"
            / "local_alert"
        )
        forbidden = (
            "eve_aura.modules.esc_timing",
            "eve_aura.modules.rat_helper",
            "eve_aura.modules.settings",
            "eve_aura.modules.ui_enhancement",
            "...esc_timing",
            "...rat_helper",
            "...settings",
            "...ui_enhancement",
        )

        violations = []
        for path in module_root.rglob("*.py"):
            source = path.read_text(encoding="utf-8")
            for dependency in forbidden:
                if dependency in source:
                    violations.append(f"{path.name}: {dependency}")

        self.assertEqual(violations, [])

    def test_local_alert_constructor_has_no_shell_navigation_parameter(self) -> None:
        parameters = inspect.signature(GameAlertSystem.__init__).parameters
        self.assertNotIn("initial_module", parameters)
        self.assertIn("process_pool", parameters)
        self.assertIn("ui_dispatcher", parameters)
        rat_parameters = inspect.signature(RatHelperView.__init__).parameters
        self.assertIn("process_pool", rat_parameters)
        self.assertIn("ui_dispatcher", rat_parameters)

    def test_local_alert_has_one_taskrunner_cancellation_source(self) -> None:
        local_alert_root = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "eve_aura"
            / "modules"
            / "local_alert"
        )
        source = "\n".join(
            path.read_text(encoding="utf-8")
            for path in local_alert_root.rglob("*.py")
        )

        self.assertNotIn("reverse_stop_event", source)
        self.assertNotIn("app.stop_event", source)
        self.assertIn("runner.wait(check_interval)", source)

    def test_monitoring_code_does_not_reach_through_root_to_shell(self) -> None:
        module_root = Path(__file__).resolve().parents[1] / "src" / "eve_aura" / "modules"
        for module_name in ("local_alert", "rat_helper"):
            for path in (module_root / module_name).rglob("*.py"):
                source = path.read_text(encoding="utf-8")
                self.assertNotIn("root._shell", source, str(path))
                self.assertNotIn('getattr(app.root, "_shell"', source, str(path))

    def test_shell_delegates_module_management_to_module_host(self) -> None:
        shell_path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "eve_aura"
            / "core"
            / "shell.py"
        )
        source = shell_path.read_text(encoding="utf-8")

        self.assertIn("self.module_host.load_modules(*module_classes)", source)
        self.assertIn("self.module_host.switch_module(module_id)", source)
        self.assertNotIn("def _cleanup_failed_module", source)
        self.assertNotIn("def _add_unavailable_module_button", source)

    def test_rat_monitor_region_delegates_background_runtime(self) -> None:
        path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "eve_aura"
            / "modules"
            / "rat_helper"
            / "services"
            / "monitor_region.py"
        )
        source = path.read_text(encoding="utf-8")

        self.assertIn("run_monitoring_loop(self)", source)
        self.assertNotIn("class _PoolWorker", source)
        self.assertLess(len(source.splitlines()), 500)

    def test_locate_window_delegates_qt_lifecycle_to_runtime_host(self) -> None:
        path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "eve_aura"
            / "modules"
            / "locate_window"
            / "module.py"
        )
        source = path.read_text(encoding="utf-8")

        self.assertIn("QtRuntimeHost(shell.root, self.log)", source)
        self.assertNotIn("def _pump_qt_events", source)
        self.assertNotIn("def _ensure_shared_initialized", source)

    def test_local_alert_detection_uses_injected_process_pool(self) -> None:
        class _Future:
            def result(self, timeout):
                self.timeout = timeout
                return {"red_count": 17}

        class _Pool:
            def __init__(self) -> None:
                self.calls = 0

            def submit_array(self, *_args, **_kwargs):
                self.calls += 1
                return _Future()

        pool = _Pool()
        app = types.SimpleNamespace(process_pool=pool)

        result = _run_red_detection(
            app,
            np.zeros((2, 2, 3), dtype=np.uint8),
            1.0,
        )

        self.assertEqual(result, 17)
        self.assertEqual(pool.calls, 1)

    def test_rat_helper_detection_no_longer_dispatches_to_process_pool(self) -> None:
        """Detection is now pure numpy — process pool dispatch was removed.

        The pool attribute may still be present on the app (shared across
        modules), but run_digit_detection no longer uses it for rat_helper.
        """
        class _Pool:
            def __init__(self) -> None:
                self.calls = 0

            def submit_array(self, *_args, **_kwargs):
                self.calls += 1
                raise AssertionError("should not be called")

        pool = _Pool()
        app = types.SimpleNamespace(process_pool=pool)

        # A 100×200 frame with three bright rows — row bands detectable
        frame = np.zeros((200, 100, 3), dtype=np.uint8)
        for y in (30, 80, 130):
            cv2.putText(frame, "42", (10, y + 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                        (255, 255, 255), 2, cv2.LINE_AA)

        result = _run_digit_detection(app, frame)

        self.assertEqual(result["count"], 3)
        self.assertEqual(pool.calls, 0)  # pool is never touched


if __name__ == "__main__":
    unittest.main()
