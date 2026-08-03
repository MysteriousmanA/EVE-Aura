"""Module hosting, navigation, fault isolation, and lifecycle orchestration."""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING, Any, Callable, Optional

from eve_aura.core.design import (
    ACTIVE_TAB_BG,
    ACTIVE_TAB_FG,
    DANGER_RED,
    INACTIVE_TAB_BG,
    INACTIVE_TAB_FG,
)
from eve_aura.core.events import Events
from eve_aura.core.module_base import BaseModule
from eve_aura.core.registry import ModuleRegistry
from eve_aura.utils.fonts import scaled_font

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


class ModuleHost:
    """Owns feature modules and their sidebar navigation state."""

    def __init__(
        self,
        shell: "ApplicationShell",
        button_parent: Any,
        *,
        registry: Optional[ModuleRegistry] = None,
        button_factory: Optional[Callable[..., Any]] = None,
        font_factory: Callable[..., Any] = scaled_font,
    ) -> None:
        self.shell = shell
        self.registry = registry if registry is not None else ModuleRegistry()
        self._button_parent = button_parent
        self._button_factory = button_factory or tk.Button
        self._font_factory = font_factory
        self._current_module_id: Optional[str] = None
        self._sidebar_buttons: dict[str, Any] = {}
        self._module_errors: dict[str, str] = {}

    @property
    def current_module_id(self) -> Optional[str]:
        return self._current_module_id

    @property
    def sidebar_buttons(self) -> dict[str, Any]:
        return self._sidebar_buttons

    @property
    def module_errors(self) -> dict[str, str]:
        return self._module_errors

    @property
    def log(self):
        return self.shell.log

    @property
    def event_bus(self):
        return self.shell.event_bus

    def load_modules(self, *module_classes: Any) -> None:
        """Register, install, and expose modules without cross-failure."""
        loaded_ids: list[str] = []
        for cls in module_classes:
            manifest = None
            instance = None
            registered = False
            try:
                manifest = cls.manifest
                if not manifest.enabled:
                    self.log.info("Skipping disabled module: %s", manifest.module_name)
                    continue
                self.registry.register(cls)
                registered = True
                instance = self.registry.instantiate(manifest.module_id)
                if instance is None:
                    raise RuntimeError("module registry returned no instance")
                instance.install(self.shell)
            except Exception as exc:
                module_id = getattr(manifest, "module_id", getattr(cls, "__name__", "unknown"))
                module_name = getattr(manifest, "module_name", getattr(cls, "__name__", module_id))
                self.log.exception("Failed to load module %s", module_id)
                self._cleanup_failed_module(instance)
                if registered:
                    self.registry.remove(module_id)
                if module_id not in self._sidebar_buttons:
                    self._add_unavailable_module_button(module_id, module_name, exc)
                continue

            button = self._button_factory(
                self._button_parent,
                text=manifest.module_name,
                command=lambda mid=manifest.module_id: self.switch_module(mid),
                relief=tk.FLAT,
                borderwidth=0,
                highlightthickness=0,
                cursor="hand2",
                anchor="center",
                font=self._font_factory(0.9),
            )
            button.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
            self._sidebar_buttons[manifest.module_id] = button
            loaded_ids.append(manifest.module_id)
            self.log.info("Loaded module: %s", manifest.module_name)

        if not self._current_module_id:
            for module_id in loaded_ids:
                if self.switch_module(module_id):
                    break

        self.event_bus.publish(Events.APP_READY)
        self.notify_modules_app_ready()

    def notify_modules_app_ready(self) -> None:
        """Let each installed module apply startup settings."""
        settings = self.shell.config_manager.all("settings")
        for instance in self.registry.get_all_instances():
            try:
                instance.on_app_ready(settings)
            except Exception:
                self.log.exception(
                    "Module %s failed during app-ready hook", instance.module_id
                )

    def switch_module(self, module_id: str) -> bool:
        """Activate one module and deactivate the current module."""
        if module_id == self._current_module_id:
            return True

        instance = self.registry.get_instance(module_id)
        if instance is None:
            self.log.warning("Unknown module: %s", module_id)
            return False

        previous_id = self._current_module_id
        previous = None
        if previous_id:
            previous = self.registry.get_instance(previous_id)
            if previous:
                try:
                    previous.on_deactivate()
                    if previous.view:
                        previous.view.pack_forget()
                except Exception:
                    self.log.exception("Failed to deactivate module %s", previous_id)
                    return False

        try:
            instance.on_activate()
            if instance.view:
                instance.view.pack(fill=tk.BOTH, expand=True)
        except Exception as exc:
            self.log.exception("Failed to activate module %s", module_id)
            manifest = instance.manifest
            self._cleanup_failed_module(instance)
            self.registry.remove(module_id)
            button = self._sidebar_buttons.get(module_id)
            if button is not None:
                button.configure(
                    text=f"{manifest.module_name}\n(不可用)",
                    state=tk.DISABLED,
                    fg=DANGER_RED,
                    disabledforeground=DANGER_RED,
                )
            self._module_errors[module_id] = str(exc) or type(exc).__name__
            if previous is not None:
                try:
                    previous.on_activate()
                    if previous.view:
                        previous.view.pack(fill=tk.BOTH, expand=True)
                except Exception:
                    self.log.exception("Failed to restore module %s", previous_id)
                    self._current_module_id = None
            return False

        self._current_module_id = module_id
        if previous_id:
            self.event_bus.publish(Events.MODULE_DEACTIVATED, module_id=previous_id)

        for registered_id, button in self._sidebar_buttons.items():
            if registered_id == module_id:
                button.configure(
                    bg=ACTIVE_TAB_BG,
                    fg=ACTIVE_TAB_FG,
                    activebackground=ACTIVE_TAB_BG,
                    activeforeground=ACTIVE_TAB_FG,
                )
            else:
                button.configure(
                    bg=INACTIVE_TAB_BG,
                    fg=INACTIVE_TAB_FG,
                    activebackground=INACTIVE_TAB_BG,
                    activeforeground=INACTIVE_TAB_FG,
                )

        self.event_bus.publish(Events.MODULE_ACTIVATED, module_id=module_id)
        return True

    def shutdown_modules(self) -> None:
        """Close all modules in reverse installation order."""
        for instance in reversed(self.registry.get_all_instances()):
            try:
                instance._close_once()
            except Exception:
                self.log.exception("Failed to shut down module %s", instance.module_id)

    def _cleanup_failed_module(self, instance: Optional[BaseModule]) -> None:
        """Best-effort cleanup for a partially installed module."""
        if instance is None:
            return
        try:
            instance._close_once()
        except Exception:
            self.log.exception("Failed to clean up module %s", instance.module_id)
        view = instance.view
        if view is not None and hasattr(view, "destroy"):
            try:
                view.destroy()
            except Exception:
                self.log.exception("Failed to destroy module view %s", instance.module_id)

    def _add_unavailable_module_button(
        self,
        module_id: str,
        module_name: str,
        error: Exception,
    ) -> None:
        self._module_errors[module_id] = str(error) or type(error).__name__
        button = self._button_factory(
            self._button_parent,
            text=f"{module_name}\n(不可用)",
            state=tk.DISABLED,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            anchor="center",
            fg=DANGER_RED,
            disabledforeground=DANGER_RED,
            font=self._font_factory(0.9),
        )
        button.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        self._sidebar_buttons[module_id] = button
