from __future__ import annotations

import types
import unittest

from eve_aura.core.events import EventBus
from eve_aura.core.module_base import BaseModule, ModuleManifest
from eve_aura.core.module_host import ModuleHost
from eve_aura.core.registry import ModuleRegistry


class _Frame:
    def __init__(self) -> None:
        self.visible = False
        self.destroyed = False

    def pack(self, **_kwargs) -> None:
        self.visible = True

    def pack_forget(self) -> None:
        self.visible = False

    def destroy(self) -> None:
        self.destroyed = True


class _Button:
    def __init__(self, _parent, **options) -> None:
        self.options = dict(options)

    def pack(self, **_kwargs) -> None:
        pass

    def configure(self, **options) -> None:
        self.options.update(options)


class _Log:
    def info(self, *_args, **_kwargs) -> None:
        pass

    def warning(self, *_args, **_kwargs) -> None:
        pass

    def exception(self, *_args, **_kwargs) -> None:
        pass


class _HealthyModule(BaseModule):
    manifest = ModuleManifest("healthy", "Healthy", sort_order=2)
    ready = False

    def install(self, shell) -> None:
        self._shell = shell
        self._view = _Frame()

    def create_view(self, parent):
        return _Frame()

    def on_app_ready(self, settings) -> None:
        type(self).ready = True


class _BrokenInstallModule(BaseModule):
    manifest = ModuleManifest("broken", "Broken", sort_order=1)
    cleaned = False

    def install(self, shell) -> None:
        self._shell = shell
        self._view = _Frame()
        raise RuntimeError("install failed")

    def create_view(self, parent):
        return _Frame()

    def on_app_closing(self) -> None:
        type(self).cleaned = True


class _BrokenConstructorModule(BaseModule):
    manifest = ModuleManifest("constructor", "Constructor", sort_order=1)

    def __init__(self) -> None:
        raise RuntimeError("construction failed")

    def install(self, shell) -> None:
        raise AssertionError("install must not be reached")

    def create_view(self, parent):
        raise AssertionError("create_view must not be reached")


class _BrokenInstallWithoutSuperModule(BaseModule):
    manifest = ModuleManifest("no_super", "No super", sort_order=1)
    cleaned = False

    def __init__(self) -> None:
        pass

    def install(self, shell) -> None:
        raise RuntimeError("install failed before base fields were initialized")

    def create_view(self, parent):
        return _Frame()

    def on_app_closing(self) -> None:
        type(self).cleaned = True


class _BrokenActivationModule(_HealthyModule):
    manifest = ModuleManifest("activation", "Activation", sort_order=0)

    def on_activate(self) -> None:
        raise RuntimeError("activation failed")


class ModuleLoadingTests(unittest.TestCase):
    def setUp(self) -> None:
        _HealthyModule.ready = False
        _BrokenInstallModule.cleaned = False
        _BrokenInstallWithoutSuperModule.cleaned = False

    def _host(self) -> ModuleHost:
        shell = types.SimpleNamespace(
            log=_Log(),
            event_bus=EventBus(),
            config_manager=types.SimpleNamespace(all=lambda _namespace: {}),
            content=object(),
        )
        return ModuleHost(
            shell,
            object(),
            button_factory=_Button,
            font_factory=lambda _scale: ("Arial", 9),
        )

    def test_invalid_and_duplicate_module_registration_is_rejected(self) -> None:
        registry = ModuleRegistry()
        with self.assertRaises(TypeError):
            registry.register(object)
        registry.register(_HealthyModule)
        with self.assertRaises(ValueError):
            registry.register(_HealthyModule)

    def test_install_failure_does_not_block_healthy_module(self) -> None:
        host = self._host()
        host.load_modules(_BrokenInstallModule, _HealthyModule)

        self.assertEqual(host.current_module_id, "healthy")
        self.assertTrue(_HealthyModule.ready)
        self.assertTrue(_BrokenInstallModule.cleaned)
        self.assertIn("broken", host.module_errors)
        self.assertEqual(host.sidebar_buttons["broken"].options["state"], "disabled")

    def test_constructor_failure_does_not_block_healthy_module(self) -> None:
        host = self._host()
        host.load_modules(_BrokenConstructorModule, _HealthyModule)

        self.assertEqual(host.current_module_id, "healthy")
        self.assertIsNone(host.registry.get_instance("constructor"))
        self.assertIn("constructor", host.module_errors)

    def test_failed_module_cleanup_tolerates_missing_super_init(self) -> None:
        host = self._host()
        host.load_modules(_BrokenInstallWithoutSuperModule, _HealthyModule)

        self.assertTrue(_BrokenInstallWithoutSuperModule.cleaned)
        self.assertEqual(host.current_module_id, "healthy")
        self.assertIn("no_super", host.module_errors)

    def test_first_activation_failure_falls_through_to_next_module(self) -> None:
        host = self._host()
        host.load_modules(_BrokenActivationModule, _HealthyModule)

        self.assertEqual(host.current_module_id, "healthy")
        self.assertIsNone(host.registry.get_instance("activation"))
        self.assertEqual(
            host.sidebar_buttons["activation"].options["state"],
            "disabled",
        )

    def test_unknown_target_does_not_hide_current_module(self) -> None:
        host = self._host()
        host.load_modules(_HealthyModule)
        current = host.registry.get_instance("healthy")

        switched = host.switch_module("missing")

        self.assertFalse(switched)
        self.assertEqual(host.current_module_id, "healthy")
        self.assertTrue(current.view.visible)


if __name__ == "__main__":
    unittest.main()
