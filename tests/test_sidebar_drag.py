from __future__ import annotations

import types
import unittest

from eve_aura.core.events import EventBus
from eve_aura.core.module_base import BaseModule, ModuleManifest
from eve_aura.core.module_host import ModuleHost


class _Button:
    _all_bindings: dict[str, object] = {}

    def __init__(self, _parent, **options) -> None:
        self.options = dict(options)
        self.command = options.get("command")
        self.bindings: dict[str, object] = {}
        self.is_packed = False
        self.root_y = 0
        self.height = 30
        self.grabbed = False

    def pack(self, **_kwargs) -> None:
        self.is_packed = True

    def pack_forget(self) -> None:
        self.is_packed = False

    def bind(self, sequence: str, func) -> None:
        self.bindings[sequence] = func

    def bind_all(self, sequence: str, func) -> None:
        _Button._all_bindings[sequence] = func

    def unbind_all(self, sequence: str) -> None:
        _Button._all_bindings.pop(sequence, None)

    def configure(self, **options) -> None:
        if "command" in options:
            self.command = options["command"]
        self.options.update(options)

    def cget(self, key: str):
        if key == "command":
            return self.command
        return self.options.get(key)

    def winfo_rooty(self) -> int:
        return self.root_y

    def winfo_height(self) -> int:
        return self.height

    def fire(self, sequence: str, event) -> object:
        """Fire a binding installed for ``sequence`` (press / motion / release)."""
        handler = self.bindings.get(sequence) or _Button._all_bindings.get(sequence)
        if handler is None:
            return None
        return handler(event)

    def invoke(self) -> object:
        """Mimic ``tk.Button.invoke()`` — call the button's ``command``."""
        command = self.command
        if command is None:
            return None
        return command()


class _Event:
    def __init__(self, y_root: int) -> None:
        self.y_root = y_root


class _Config:
    def __init__(self) -> None:
        self.namespaces: dict[str, dict] = {"shell": {}}

    def all(self, namespace: str) -> dict:
        return self.namespaces.setdefault(namespace, {})

    def save(self, namespace: str, data: dict) -> bool:
        self.namespaces[namespace] = dict(data)
        return True


class _Log:
    def info(self, *_args, **_kwargs) -> None:
        pass

    def warning(self, *_args, **_kwargs) -> None:
        pass

    def exception(self, *_args, **_kwargs) -> None:
        pass


class _HealthyModule(BaseModule):
    manifest = ModuleManifest("healthy", "Healthy")

    def install(self, shell) -> None:
        self._shell = shell

    def create_view(self, parent):
        return parent


class _OtherModule(_HealthyModule):
    manifest = ModuleManifest("other", "Other")


class _ThirdModule(_HealthyModule):
    manifest = ModuleManifest("third", "Third")


class SidebarDragTests(unittest.TestCase):
    def setUp(self) -> None:
        _Button._all_bindings.clear()

    def _host(self, config: _Config, modules) -> ModuleHost:
        shell = types.SimpleNamespace(
            log=_Log(),
            event_bus=EventBus(),
            config_manager=config,
        )
        return ModuleHost(shell, object(), button_factory=_Button)

    def test_saved_order_is_applied_on_load(self) -> None:
        config = _Config()
        config.namespaces["shell"] = {
            "sidebar_order": ["third", "other", "healthy"]
        }
        host = self._host(config, [_HealthyModule, _OtherModule, _ThirdModule])

        host.load_modules(_HealthyModule, _OtherModule, _ThirdModule)

        self.assertEqual(
            host._sidebar_order,
            ["third", "other", "healthy"],
        )

    def test_stale_ids_in_saved_order_are_dropped(self) -> None:
        config = _Config()
        config.namespaces["shell"] = {
            "sidebar_order": ["ghost", "other", "healthy"]
        }
        host = self._host(config, [_HealthyModule, _OtherModule])

        host.load_modules(_HealthyModule, _OtherModule)

        self.assertEqual(host._sidebar_order, ["other", "healthy"])

    def test_drag_reorder_persists_new_order(self) -> None:
        config = _Config()
        host = self._host(config, [_HealthyModule, _OtherModule, _ThirdModule])
        host.load_modules(_HealthyModule, _OtherModule, _ThirdModule)

        buttons = host._sidebar_buttons
        # Set geometry: three stacked buttons each 30px tall starting at y=100.
        buttons["healthy"].root_y = 100
        buttons["other"].root_y = 130
        buttons["third"].root_y = 160

        # Drag "third" (center y=175) up to the "healthy" slot (center y=115).
        buttons["third"].fire(
            "<ButtonPress-1>", _Event(y_root=175)
        )
        buttons["third"].fire(
            "<B1-Motion>", _Event(y_root=120)
        )
        result = buttons["third"].fire(
            "<ButtonRelease-1>", _Event(y_root=115)
        )

        self.assertEqual(result, "break")
        self.assertEqual(host._sidebar_order, ["third", "healthy", "other"])
        self.assertEqual(
            config.namespaces["shell"]["sidebar_order"],
            ["third", "healthy", "other"],
        )

    def test_click_without_drag_does_not_reorder(self) -> None:
        config = _Config()
        host = self._host(config, [_HealthyModule, _OtherModule])
        host.load_modules(_HealthyModule, _OtherModule)

        buttons = host._sidebar_buttons
        buttons["healthy"].root_y = 100
        buttons["other"].root_y = 130

        switches: list[str] = []
        original = buttons["healthy"].command
        buttons["healthy"].configure(command=lambda mid="healthy": switches.append(mid))

        buttons["healthy"].fire("<ButtonPress-1>", _Event(y_root=110))
        result = buttons["healthy"].fire("<ButtonRelease-1>", _Event(y_root=112))

        self.assertNotEqual(result, "break")
        self.assertEqual(host._sidebar_order, ["healthy", "other"])
        # A plain click must still trigger the module switch (command was
        # temporarily suppressed during the press, so we re-invoke it).
        self.assertEqual(switches, ["healthy"])
        # Original command is restored for future clicks.
        self.assertIsNotNone(buttons["healthy"].command)
        buttons["healthy"].configure(command=original)

    def test_reorder_happens_during_motion_not_only_on_release(self) -> None:
        """Long-press dragging re-orders live as the pointer moves."""
        config = _Config()
        host = self._host(config, [_HealthyModule, _OtherModule, _ThirdModule])
        host.load_modules(_HealthyModule, _OtherModule, _ThirdModule)

        buttons = host._sidebar_buttons
        buttons["healthy"].root_y = 100
        buttons["other"].root_y = 130
        buttons["third"].root_y = 160

        buttons["third"].fire("<ButtonPress-1>", _Event(y_root=175))
        # Still within threshold — no reorder yet.
        buttons["third"].fire("<B1-Motion>", _Event(y_root=172))
        self.assertEqual(host._sidebar_order, ["healthy", "other", "third"])
        # Cross the threshold while holding — order changes mid-drag.
        buttons["third"].fire("<B1-Motion>", _Event(y_root=115))
        self.assertEqual(host._sidebar_order, ["third", "healthy", "other"])
        # Order persists after release.
        result = buttons["third"].fire("<ButtonRelease-1>", _Event(y_root=115))
        self.assertEqual(result, "break")
        self.assertEqual(
            config.namespaces["shell"]["sidebar_order"],
            ["third", "healthy", "other"],
        )

    def test_drag_downward_reorders_live(self) -> None:
        config = _Config()
        host = self._host(config, [_HealthyModule, _OtherModule, _ThirdModule])
        host.load_modules(_HealthyModule, _OtherModule, _ThirdModule)

        buttons = host._sidebar_buttons
        buttons["healthy"].root_y = 100
        buttons["other"].root_y = 130
        buttons["third"].root_y = 160

        # Drag the top button down to the third slot.
        buttons["healthy"].fire("<ButtonPress-1>", _Event(y_root=110))
        buttons["healthy"].fire("<B1-Motion>", _Event(y_root=170))
        self.assertEqual(host._sidebar_order, ["other", "third", "healthy"])

        buttons["healthy"].fire("<ButtonRelease-1>", _Event(y_root=170))
        self.assertEqual(host._sidebar_order, ["other", "third", "healthy"])

    def test_global_motion_binding_is_installed_and_cleaned_up(self) -> None:
        config = _Config()
        host = self._host(config, [_HealthyModule, _OtherModule])
        host.load_modules(_HealthyModule, _OtherModule)

        buttons = host._sidebar_buttons
        buttons["healthy"].root_y = 100
        buttons["other"].root_y = 130

        self.assertNotIn("<B1-Motion>", _Button._all_bindings)
        buttons["healthy"].fire("<ButtonPress-1>", _Event(y_root=110))
        # Drag start installs global motion + release handlers.
        self.assertIn("<B1-Motion>", _Button._all_bindings)
        self.assertIn("<ButtonRelease-1>", _Button._all_bindings)
        buttons["healthy"].fire("<B1-Motion>", _Event(y_root=160))
        self.assertEqual(host._sidebar_order, ["other", "healthy"])

        buttons["healthy"].fire("<ButtonRelease-1>", _Event(y_root=160))
        # Release unwinds the global handlers.
        self.assertNotIn("<B1-Motion>", _Button._all_bindings)
        self.assertNotIn("<ButtonRelease-1>", _Button._all_bindings)
        self.assertEqual(host._drag_module_id, None)


if __name__ == "__main__":
    unittest.main()
