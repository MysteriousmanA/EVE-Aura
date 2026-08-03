"""Module registry — discovers and manages feature modules.

The registry knows about every module in the application.  Modules are
registered via a data-driven list, not hard-coded imports in the shell.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Type

from eve_aura.core.module_base import BaseModule, ModuleManifest

log = logging.getLogger("eve_aura.registry")


class ModuleRegistry:
    """Holds the set of known modules and can instantiate them on demand."""

    def __init__(self):
        self._manifests: Dict[str, ModuleManifest] = {}
        self._classes: Dict[str, Type[BaseModule]] = {}
        self._instances: Dict[str, BaseModule] = {}
        self._order: List[str] = []

    # ── registration ───────────────────────────────────────────────

    def register(self, module_cls: Type[BaseModule]) -> None:
        """Register a module class. The manifest is read from the class."""
        if not isinstance(module_cls, type) or not issubclass(module_cls, BaseModule):
            raise TypeError("module_cls must be a BaseModule subclass")
        manifest = module_cls.manifest
        if not isinstance(manifest, ModuleManifest):
            raise TypeError("module manifest must be a ModuleManifest")
        if not manifest.module_id or not manifest.module_name:
            raise ValueError("module_id and module_name must not be empty")
        if manifest.module_id in self._classes:
            raise ValueError(f"duplicate module id: {manifest.module_id}")
        self._manifests[manifest.module_id] = manifest
        self._classes[manifest.module_id] = module_cls
        if manifest.module_id not in self._order:
            self._order.append(manifest.module_id)

    def register_many(self, *module_classes: Type[BaseModule]) -> None:
        for cls in module_classes:
            self.register(cls)

    # ── query ──────────────────────────────────────────────────────

    def get_manifests(self, include_disabled: bool = False) -> List[ModuleManifest]:
        """Return sorted manifest list."""
        result = []
        for mid in self._order:
            m = self._manifests.get(mid)
            if m and (include_disabled or m.enabled):
                result.append(m)
        result.sort(key=lambda m: m.sort_order)
        return result

    def get_module_ids(self) -> List[str]:
        return [m.module_id for m in self.get_manifests()]

    def get_instance(self, module_id: str) -> Optional[BaseModule]:
        """Return an already-instantiated module, or None."""
        return self._instances.get(module_id)

    def get_all_instances(self) -> List[BaseModule]:
        """Return all instantiated modules in display order."""
        return [self._instances[mid] for mid in self._order if mid in self._instances]

    def remove(self, module_id: str) -> Optional[BaseModule]:
        """Remove a registered module and return its instance, if any."""
        instance = self._instances.pop(module_id, None)
        self._classes.pop(module_id, None)
        self._manifests.pop(module_id, None)
        try:
            self._order.remove(module_id)
        except ValueError:
            pass
        return instance

    # ── lifecycle ──────────────────────────────────────────────────

    def instantiate(self, module_id: str) -> Optional[BaseModule]:
        """Create (but do NOT install) a module instance. Idempotent."""
        if module_id in self._instances:
            return self._instances[module_id]

        cls = self._classes.get(module_id)
        if cls is None:
            log.error("Unknown module id: %s", module_id)
            return None

        instance = cls()
        self._instances[module_id] = instance
        return instance
