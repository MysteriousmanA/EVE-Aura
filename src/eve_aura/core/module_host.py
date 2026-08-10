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

_SIDEBAR_ORDER_KEY = "sidebar_order"
_ACTIVE_MODULE_KEY = "active_module"
_SIDEBAR_CONFIG_NAMESPACE = "shell"
_DRAG_THRESHOLD = 5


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
        self._sidebar_order: list[str] = []
        self._drag_module_id: Optional[str] = None
        self._drag_start_y: int = 0
        self._drag_moved: bool = False
        self._drag_button: Optional[Any] = None
        self._drag_orig_command: Optional[Any] = None
        self._drag_can_bind_all: bool = False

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
        saved_order = self._load_saved_sidebar_order()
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
            self._bind_sidebar_drag(button, manifest.module_id)
            button.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
            self._sidebar_buttons[manifest.module_id] = button
            self._sidebar_order.append(manifest.module_id)
            loaded_ids.append(manifest.module_id)
            self.log.info("Loaded module: %s", manifest.module_name)

        if saved_order:
            self._apply_saved_sidebar_order(saved_order)

        if not self._current_module_id:
            # Restore the last-active module when possible, so the app
            # reopens on the page the user left off instead of always
            # landing on the first (default) module.
            saved_active = self._load_saved_active_module()
            restored = (
                saved_active
                and saved_active in self._sidebar_buttons
                and self.switch_module(saved_active)
            )
            if not restored:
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
        self._save_active_module(module_id)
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
        self._sidebar_order.append(module_id)

    # ── sidebar drag-to-reorder ────────────────────────────────────

    def _load_saved_active_module(self) -> Optional[str]:
        """Return the persisted last-active module id, or None."""
        try:
            data = self.shell.config_manager.all(_SIDEBAR_CONFIG_NAMESPACE)
        except Exception:
            return None
        value = data.get(_ACTIVE_MODULE_KEY) if isinstance(data, dict) else None
        return str(value) if isinstance(value, str) and value else None

    def _save_active_module(self, module_id: str) -> None:
        """Persist the currently active module id."""
        try:
            config = self.shell.config_manager.all(_SIDEBAR_CONFIG_NAMESPACE)
        except Exception:
            config = {}
        if not isinstance(config, dict):
            config = {}
        config[_ACTIVE_MODULE_KEY] = module_id
        try:
            self.shell.config_manager.save(_SIDEBAR_CONFIG_NAMESPACE, config)
        except Exception:
            self.log.exception("Failed to persist active module")

    def _load_saved_sidebar_order(self) -> list[str]:
        """Return the persisted sidebar button order, if any."""
        try:
            data = self.shell.config_manager.all(_SIDEBAR_CONFIG_NAMESPACE)
        except Exception:
            return []
        raw = data.get(_SIDEBAR_ORDER_KEY) if isinstance(data, dict) else None
        if not isinstance(raw, list):
            return []
        return [str(item) for item in raw if isinstance(item, (str, int))]

    def _save_sidebar_order(self) -> None:
        """Persist the current sidebar button order."""
        try:
            config = self.shell.config_manager.all(_SIDEBAR_CONFIG_NAMESPACE)
        except Exception:
            config = {}
        config[_SIDEBAR_ORDER_KEY] = list(self._sidebar_order)
        try:
            self.shell.config_manager.save(_SIDEBAR_CONFIG_NAMESPACE, config)
        except Exception:
            self.log.exception("Failed to persist sidebar order")

    def _apply_saved_sidebar_order(self, saved_order: list[str]) -> None:
        """Re-order loaded buttons to match the saved order.

        Only module IDs that are actually loaded are kept; unknown IDs from
        a stale config are silently dropped.
        """
        if len(self._sidebar_buttons) < 2:
            return
        known = list(self._sidebar_buttons)
        desired = [mid for mid in saved_order if mid in known]
        for mid in known:
            if mid not in desired:
                desired.append(mid)
        if desired == self._sidebar_order:
            return
        self._sidebar_order = desired
        for button in self._sidebar_buttons.values():
            button.pack_forget()
        for mid in self._sidebar_order:
            self._sidebar_buttons[mid].pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

    def _bind_sidebar_drag(self, button: Any, module_id: str) -> None:
        """Attach a press handler to a sidebar button when supported.

        Motion and release are bound globally (``bind_all``) only during an
        active drag so the pointer can leave the button without losing the
        drag — a plain widget bind stops firing once the mouse crosses the
        button border, which made long-press dragging silently fail.
        """
        if not hasattr(button, "bind"):
            return
        button.bind(
            "<ButtonPress-1>",
            lambda event, mid=module_id: self._on_drag_start(event, mid),
        )

    def _on_drag_start(self, event, module_id: str) -> None:
        """Begin a drag operation on a sidebar button."""
        if module_id not in self._sidebar_buttons:
            return
        self._drag_module_id = module_id
        self._drag_start_y = event.y_root
        self._drag_moved = False
        button = self._sidebar_buttons[module_id]
        self._drag_button = button
        self._drag_can_bind_all = hasattr(button, "bind_all") and hasattr(
            button, "unbind_all"
        )
        try:
            self._drag_orig_command = button.cget("command")
        except Exception:
            self._drag_orig_command = None
        # Suppress the click handler while dragging so reordering doesn't
        # also trigger a module switch.
        button.configure(command=lambda: None)
        # Capture motion + release globally so the drag survives the pointer
        # leaving the button. A regular widget-level bind would stop firing
        # the moment the mouse crosses the button border.
        if self._drag_can_bind_all:
            button.bind_all("<B1-Motion>", self._on_drag_motion)
            button.bind_all("<ButtonRelease-1>", self._on_drag_end)

    def _on_drag_motion(self, event) -> None:
        """Re-order sidebar buttons live while the pointer is dragged."""
        if self._drag_module_id is None:
            return
        if not self._drag_moved:
            if abs(event.y_root - self._drag_start_y) <= _DRAG_THRESHOLD:
                return
            self._drag_moved = True
        self._reorder_to_pointer(event.y_root)

    def _reorder_to_pointer(self, y_root: int) -> None:
        """Swap the dragged button into the index nearest the pointer."""
        if len(self._sidebar_order) < 2:
            return
        module_id = self._drag_module_id
        target = self._sidebar_order.index(module_id)
        new_index = self._pointer_to_index(y_root)
        if new_index is None or new_index == target:
            return
        self._sidebar_order.pop(target)
        self._sidebar_order.insert(new_index, module_id)
        self._repack_sidebar_buttons()

    def _repack_sidebar_buttons(self) -> None:
        """Re-pack all sidebar buttons in the current order."""
        for btn in self._sidebar_buttons.values():
            btn.pack_forget()
        for mid in self._sidebar_order:
            self._sidebar_buttons[mid].pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

    def _on_drag_end(self, event):
        """Finish a drag operation and persist the new order.

        Returns "break" after a real drag so the button's built-in command
        (module switch) is not fired on release.

        For a plain click (no drag), the Button class binding already
        invoked the suppressed no-op command during release, so we must
        re-invoke the original command manually here to restore normal
        click behaviour.
        """
        if self._drag_module_id is None:
            return None
        module_id = self._drag_module_id
        button = self._drag_button
        original_command = self._drag_orig_command
        can_bind_all = self._drag_can_bind_all
        self._drag_module_id = None
        self._drag_button = None
        self._drag_orig_command = None
        self._drag_can_bind_all = False

        if button is not None:
            if can_bind_all:
                try:
                    button.unbind_all("<B1-Motion>")
                except Exception:
                    pass
                try:
                    button.unbind_all("<ButtonRelease-1>")
                except Exception:
                    pass

        if not self._drag_moved:
            # Plain click — re-fire the original command because the Button
            # class binding already ran against the no-op command we
            # installed on press.
            if button is not None and original_command is not None:
                try:
                    button.configure(command=original_command)
                except Exception:
                    pass
                invoke = getattr(button, "invoke", None)
                if invoke is not None:
                    try:
                        invoke()
                    except Exception:
                        pass
            return None

        # Real drag — restore the command for future clicks and persist order.
        if button is not None:
            try:
                button.configure(command=original_command)
            except Exception:
                pass
        self._save_sidebar_order()
        return "break"

    def _pointer_to_index(self, y_root: int) -> Optional[int]:
        """Map a pointer Y position to the sidebar button index it hovers."""
        best_index: Optional[int] = None
        best_distance: Optional[int] = None
        for index, mid in enumerate(self._sidebar_order):
            button = self._sidebar_buttons[mid]
            try:
                top = button.winfo_rooty()
                height = button.winfo_height()
            except Exception:
                continue
            center = top + height / 2.0
            distance = abs(y_root - center)
            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_index = index
        return best_index
