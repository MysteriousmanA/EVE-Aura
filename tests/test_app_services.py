from __future__ import annotations

import tempfile
import unittest

from eve_aura.core.app_services import AppServices
from eve_aura.core.shell import ApplicationShell


class AppServicesTests(unittest.TestCase):
    def test_default_containers_are_complete_and_isolated(self) -> None:
        with tempfile.TemporaryDirectory() as first_dir, tempfile.TemporaryDirectory() as second_dir:
            first = AppServices.create(first_dir)
            second = AppServices.create(second_dir)

            self.assertIsNot(first.event_bus, second.event_bus)
            self.assertIsNot(first.config_manager, second.config_manager)
            self.assertEqual(first.config_manager.cache_dir, first_dir)
            self.assertEqual(second.config_manager.cache_dir, second_dir)
            self.assertIsNotNone(first.audio_service)
            self.assertIsNotNone(first.screen_capture)
            self.assertIsNotNone(first.process_pool)

    def test_shell_binds_compatibility_aliases_to_container(self) -> None:
        with tempfile.TemporaryDirectory() as cache_dir:
            services = AppServices.create(cache_dir)
            shell = object.__new__(ApplicationShell)

            shell._bind_services(services)

            self.assertIs(shell.services, services)
            self.assertIs(shell.event_bus, services.event_bus)
            self.assertIs(shell.config_manager, services.config_manager)
            self.assertIs(shell.audio_service, services.audio_service)
            self.assertIs(shell.screen_capture, services.screen_capture)
            self.assertIs(shell.process_pool, services.process_pool)

    def test_shell_rejects_ambiguous_service_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as cache_dir:
            services = AppServices.create(cache_dir)

            with self.assertRaises(ValueError):
                ApplicationShell(cache_dir=cache_dir, services=services)


if __name__ == "__main__":
    unittest.main()
