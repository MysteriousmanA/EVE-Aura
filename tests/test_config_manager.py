from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from eve_aura.services.config_manager import ConfigManager


class ConfigManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.cache_dir = Path(self._temporary_directory.name)
        self.manager = ConfigManager(str(self.cache_dir), debounce_delay=60.0)

    def tearDown(self) -> None:
        self.manager.flush()
        self._temporary_directory.cleanup()

    def _run_with_timeout(self, operation, timeout: float = 1.0) -> None:
        failure: list[BaseException] = []

        def target() -> None:
            try:
                operation()
            except BaseException as exc:  # propagate worker failures to the test
                failure.append(exc)

        worker = threading.Thread(target=target, daemon=True)
        worker.start()
        worker.join(timeout)
        self.assertFalse(worker.is_alive(), "configuration operation deadlocked")
        if failure:
            raise failure[0]

    def test_first_get_set_and_delete_do_not_deadlock(self) -> None:
        self._run_with_timeout(
            lambda: self.assertEqual(
                self.manager.get("new_namespace", "missing", "fallback"),
                "fallback",
            )
        )
        self._run_with_timeout(
            lambda: self.manager.set("another_namespace", "enabled", True)
        )
        self._run_with_timeout(
            lambda: self.manager.delete("third_namespace", "missing")
        )

    def test_flush_persists_debounced_changes(self) -> None:
        self.manager.set("settings", "enabled", True)
        self.manager.flush("settings")

        reloaded = ConfigManager(str(self.cache_dir))
        self.assertTrue(reloaded.get("settings", "enabled"))

    def test_invalid_json_is_treated_as_empty_configuration(self) -> None:
        path = self.cache_dir / "settings_config.json"
        path.write_text("{not valid json", encoding="utf-8")

        self.assertEqual(self.manager.load("settings"), {})

    def test_legacy_json_is_imported_without_removing_source(self) -> None:
        legacy_path = self.cache_dir / "ui_enhancement_cache.json"
        legacy_data = {"lines": [{"note": "line 1"}], "default_width": 2}
        legacy_path.write_text(
            json.dumps(legacy_data, ensure_ascii=False),
            encoding="utf-8",
        )

        loaded = self.manager.load_with_legacy_json(
            "ui_enhancement",
            "ui_enhancement_cache.json",
        )

        self.assertEqual(loaded, legacy_data)
        self.assertTrue(legacy_path.exists())
        new_path = self.cache_dir / "ui_enhancement_config.json"
        self.assertEqual(json.loads(new_path.read_text(encoding="utf-8")), legacy_data)

    def test_new_namespace_file_takes_priority_over_legacy_json(self) -> None:
        self.manager.save("ui_enhancement", {"lines": ["new"]})
        legacy_path = self.cache_dir / "ui_enhancement_cache.json"
        legacy_path.write_text('{"lines": ["old"]}', encoding="utf-8")

        loaded = self.manager.load_with_legacy_json(
            "ui_enhancement",
            "ui_enhancement_cache.json",
        )

        self.assertEqual(loaded, {"lines": ["new"]})

    def test_legacy_import_rejects_paths_outside_cache_directory(self) -> None:
        with self.assertRaises(ValueError):
            self.manager.load_with_legacy_json("settings", "../settings.json")

    def test_clear_cancels_pending_save_and_persists_empty_namespace(self) -> None:
        self.manager.set("settings", "enabled", True)
        self.manager.clear("settings")

        self.assertEqual(self.manager.cache_dir, str(self.cache_dir))
        reloaded = ConfigManager(str(self.cache_dir))
        self.assertEqual(reloaded.all("settings"), {})

    def test_failed_write_preserves_previous_file(self) -> None:
        self.manager.save("settings", {"version": 1})
        path = self.cache_dir / "settings_config.json"

        with self.assertLogs("eve_aura.services.config_manager", level="ERROR") as logs:
            with mock.patch(
                "eve_aura.services.config_manager.json.dump",
                side_effect=OSError("simulated write failure"),
            ):
                saved = self.manager.save("settings", {"version": 2})

        self.assertFalse(saved)
        self.assertIn("Failed to persist configuration", logs.output[0])
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"version": 1})
        self.assertEqual(self.manager.all("settings"), {"version": 1})
        temporary_files = [
            name for name in os.listdir(self.cache_dir) if name.endswith(".tmp")
        ]
        self.assertEqual(temporary_files, [])

    def test_failed_debounced_write_is_retried_by_flush(self) -> None:
        self.manager.set("settings", "version", 2)
        timer = self.manager._debounce_timers.pop("settings")
        timer.cancel()

        with mock.patch.object(self.manager, "_write_to_disk", return_value=False):
            self.manager._on_debounce_fire("settings", {"version": 2})

        self.manager.flush()
        reloaded = ConfigManager(str(self.cache_dir))
        self.assertEqual(reloaded.all("settings"), {"version": 2})


if __name__ == "__main__":
    unittest.main()
