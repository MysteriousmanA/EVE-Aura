from __future__ import annotations

import tempfile
import types
import unittest
from unittest import mock

from eve_aura.core.events import EventBus, Events
from eve_aura.modules.local_alert.module import LocalAlertModule
from eve_aura.modules.settings.module import SettingsController
from eve_aura.services.config_manager import ConfigManager


class _Variable:
    def __init__(self, value=False) -> None:
        self.value = value

    def get(self):
        return self.value

    def set(self, value) -> None:
        self.value = value


class SettingsIntegrationTests(unittest.TestCase):
    def test_saving_settings_persists_and_publishes_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as cache_dir:
            bus = EventBus()
            received = []
            bus.subscribe(Events.SETTINGS_CHANGED, lambda settings: received.append(settings))
            controller = object.__new__(SettingsController)
            controller._config_manager = ConfigManager(cache_dir)
            controller._event_bus = bus
            controller.minimize_to_tray_enabled = _Variable(True)
            controller.alert_popup_window_var = _Variable(False)
            controller.auto_start_alert = _Variable(True)
            controller.auto_start_rat_helper = _Variable(False)
            controller.auto_place_window = _Variable(True)

            controller.save_settings()

            self.assertEqual(received, [controller._current_settings()])
            self.assertEqual(
                controller._config_manager.all("settings"),
                controller._current_settings(),
            )

    def test_local_alert_owns_legacy_parameter_sync(self) -> None:
        popup_var = _Variable(True)
        alert_app = types.SimpleNamespace(
            alert_popup_window_enabled=True,
            alert_popup_window_var=popup_var,
        )
        module = LocalAlertModule()
        module._alert_app = alert_app

        with mock.patch(
            "eve_aura.modules.local_alert.config.parameters.save_parameters_to_cache"
        ) as save:
            module._on_settings_changed({"alert_popup": False})

        self.assertFalse(alert_app.alert_popup_window_enabled)
        self.assertFalse(popup_var.get())
        save.assert_called_once_with(alert_app)

    def test_clear_settings_only_resets_global_settings_namespace(self) -> None:
        with tempfile.TemporaryDirectory() as cache_dir:
            manager = ConfigManager(cache_dir)
            manager.save("settings", {"alert_popup": False})
            manager.save("ui_enhancement", {"lines": [1]})
            bus = EventBus()
            received = []
            bus.subscribe(Events.SETTINGS_CHANGED, lambda settings: received.append(settings))
            controller = object.__new__(SettingsController)
            controller._config_manager = manager
            controller._event_bus = bus
            controller._log = types.SimpleNamespace(info=lambda _message: None)
            controller.minimize_to_tray_enabled = _Variable(True)
            controller.alert_popup_window_var = _Variable(False)
            controller.auto_start_alert = _Variable(True)
            controller.auto_start_rat_helper = _Variable(True)
            controller.auto_place_window = _Variable(True)

            with mock.patch(
                "eve_aura.modules.settings.module.messagebox.askyesno",
                return_value=True,
            ), mock.patch("eve_aura.modules.settings.module.messagebox.showinfo"):
                controller.clear_settings_cache()

            self.assertEqual(manager.all("settings"), {})
            self.assertEqual(manager.all("ui_enhancement"), {"lines": [1]})
            self.assertEqual(received, [dict(SettingsController.DEFAULTS)])


if __name__ == "__main__":
    unittest.main()
