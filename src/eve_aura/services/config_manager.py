"""Unified configuration manager for EVE-Aura.

Replaces the individual JSON cache file handling scattered across modules:
- LOCALALERT/config/parameters.py  (ParameterCache.json)
- LOCALALERT/config/region_cache.py  (ZoneCache.json)
- RATHELPER/config/config.py  (rathelper_cache.json)
- UI_ENHANCEMENT/services/cache.py  (ui_enhancement_cache.json)

All modules use a single ConfigManager instance backed by the same
cache directory. Values are namespaced by module_id.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import tempfile
import threading
from copy import deepcopy
from typing import Any, Dict, Optional


logger = logging.getLogger(__name__)


def default_cache_dir() -> str:
    """Return the standard cache directory for source and frozen runs."""
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.dirname(sys.executable), "cache")
    package_root = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
    return os.path.join(package_root, "cache")


class ConfigManager:
    """Thread-safe key-value store persisted to JSON files.

    Each module gets its own namespace (via module_id).  Values are
    transparently written to disk on every set.

    Usage:
        cm = ConfigManager(cache_dir)
        cm.set("local_alert", "check_interval", 0.5)
        interval = cm.get("local_alert", "check_interval", default=1.0)
    """

    def __init__(self, cache_dir: str, debounce_delay: float = 2.0):
        self._cache_dir = cache_dir
        self._data: Dict[str, Dict[str, Any]] = {}
        # Public operations may lazily call load() while already holding the
        # manager lock.  An RLock keeps that path atomic without self-deadlock.
        self._lock = threading.RLock()
        self._debounce_timers: Dict[str, threading.Timer] = {}
        self._dirty_namespaces: set[str] = set()
        self._debounce_delay = debounce_delay
        os.makedirs(cache_dir, exist_ok=True)

    # ── file paths ─────────────────────────────────────────────────

    @property
    def cache_dir(self) -> str:
        """Read-only path containing all managed namespace files."""
        return self._cache_dir

    def _file_path(self, namespace: str) -> str:
        return os.path.join(self._cache_dir, f"{namespace}_config.json")

    # ── core API ───────────────────────────────────────────────────

    def load(self, namespace: str) -> Dict[str, Any]:
        """Load config for a namespace from disk. Returns {} if none exists."""
        with self._lock:
            if namespace in self._data:
                return deepcopy(self._data[namespace])

            path = self._file_path(namespace)
            if not os.path.exists(path):
                self._data[namespace] = {}
                return {}

            try:
                with open(path, "r", encoding="utf-8") as f:
                    self._data[namespace] = json.load(f)
            except (json.JSONDecodeError, OSError):
                self._data[namespace] = {}

            return deepcopy(self._data[namespace])

    def load_with_legacy_json(
        self,
        namespace: str,
        legacy_filename: str,
    ) -> Dict[str, Any]:
        """Load a namespace, importing a legacy JSON file when necessary.

        The legacy file must be a plain filename inside ``cache_dir``. It is
        imported only when the new namespace file does not exist and is never
        deleted or modified.
        """
        if os.path.basename(legacy_filename) != legacy_filename:
            raise ValueError("legacy_filename must not contain path components")

        with self._lock:
            if os.path.exists(self._file_path(namespace)):
                return self.load(namespace)

            legacy_path = os.path.join(self._cache_dir, legacy_filename)
            if not os.path.exists(legacy_path):
                return self.load(namespace)

            try:
                with open(legacy_path, "r", encoding="utf-8") as file:
                    legacy_data = json.load(file)
            except (json.JSONDecodeError, OSError):
                logger.warning(
                    "Failed to load legacy configuration file %r",
                    legacy_path,
                    exc_info=True,
                )
                return self.load(namespace)

            if not isinstance(legacy_data, dict):
                logger.warning(
                    "Ignoring legacy configuration %r: root value is not an object",
                    legacy_path,
                )
                return self.load(namespace)

            if self.save(namespace, legacy_data):
                logger.info(
                    "Imported legacy configuration %r into namespace %r",
                    legacy_filename,
                    namespace,
                )
                return deepcopy(legacy_data)
            return self.load(namespace)

    def save(self, namespace: str, data: Dict[str, Any]) -> bool:
        """Atomically write config for a namespace to disk (immediate, no debounce)."""
        with self._lock:
            had_previous = namespace in self._data
            previous = deepcopy(self._data.get(namespace))
            self._data[namespace] = deepcopy(data)
            if self._write_to_disk(namespace, data):
                self._dirty_namespaces.discard(namespace)
                return True
            if had_previous:
                self._data[namespace] = previous
            else:
                self._data.pop(namespace, None)
            return False

    def _write_to_disk(self, namespace: str, data: Dict[str, Any]) -> bool:
        """Atomically write JSON to disk; caller must hold ``self._lock``.

        The temporary file lives beside the destination so ``os.replace`` is
        atomic on the target filesystem.  A failed write leaves the previous
        configuration untouched.
        """
        path = self._file_path(namespace)
        temporary_path: Optional[str] = None
        try:
            descriptor, temporary_path = tempfile.mkstemp(
                prefix=f".{namespace}_config_",
                suffix=".tmp",
                dir=self._cache_dir,
            )
            with os.fdopen(descriptor, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary_path, path)
            temporary_path = None
            return True
        except (OSError, TypeError, ValueError):
            logger.exception("Failed to persist configuration namespace %r", namespace)
            return False
        finally:
            if temporary_path is not None:
                try:
                    os.unlink(temporary_path)
                except FileNotFoundError:
                    pass
                except OSError:
                    logger.warning(
                        "Failed to remove temporary configuration file %r",
                        temporary_path,
                        exc_info=True,
                    )

    def _schedule_debounced_save(self, namespace: str) -> None:
        """Schedule a debounced disk write for a namespace (caller holds lock)."""
        # Cancel any pending timer for this namespace
        timer = self._debounce_timers.pop(namespace, None)
        if timer is not None:
            timer.cancel()

        # Schedule a new timer
        data_snapshot = deepcopy(self._data.get(namespace, {}))
        timer = threading.Timer(
            self._debounce_delay,
            self._on_debounce_fire,
            args=(namespace, data_snapshot),
        )
        timer.daemon = True
        self._debounce_timers[namespace] = timer
        timer.start()

    def _on_debounce_fire(self, namespace: str, data_snapshot: Dict[str, Any]) -> None:
        """Called by the debounce timer — write to disk."""
        with self._lock:
            # Remove the timer reference
            self._debounce_timers.pop(namespace, None)
            # Write the snapshot (if in-memory data hasn't diverged, use live data)
            if self._write_to_disk(namespace, self._data.get(namespace, data_snapshot)):
                self._dirty_namespaces.discard(namespace)

    def flush(self, namespace: Optional[str] = None) -> None:
        """Cancel pending debounce timers and write immediately.

        If namespace is None, flush all namespaces.
        Call this before app shutdown to ensure no data is lost.
        """
        with self._lock:
            if namespace is None:
                namespaces = list(
                    set(self._debounce_timers) | self._dirty_namespaces
                )
            else:
                namespaces = (
                    [namespace]
                    if namespace in self._debounce_timers
                    or namespace in self._dirty_namespaces
                    else []
                )

            for ns in namespaces:
                timer = self._debounce_timers.pop(ns, None)
                if timer is not None:
                    timer.cancel()
                if ns in self._data:
                    if self._write_to_disk(ns, self._data[ns]):
                        self._dirty_namespaces.discard(ns)

    def get(self, namespace: str, key: str, default: Any = None) -> Any:
        """Read a single config value."""
        with self._lock:
            if namespace not in self._data:
                self.load(namespace)
            return self._data.get(namespace, {}).get(key, default)

    def set(self, namespace: str, key: str, value: Any) -> None:
        """Set a single config value and persist (debounced)."""
        with self._lock:
            if namespace not in self._data:
                self.load(namespace)
            self._data[namespace][key] = value
            self._dirty_namespaces.add(namespace)
            self._schedule_debounced_save(namespace)

    def delete(self, namespace: str, key: str) -> None:
        """Remove a config key (debounced persist)."""
        with self._lock:
            if namespace not in self._data:
                self.load(namespace)
            self._data[namespace].pop(key, None)
            self._dirty_namespaces.add(namespace)
            self._schedule_debounced_save(namespace)

    def clear(self, namespace: str) -> bool:
        """Reset one namespace to an empty configuration immediately."""
        with self._lock:
            had_previous = namespace in self._data
            previous = deepcopy(self._data.get(namespace))
            timer = self._debounce_timers.pop(namespace, None)
            if timer is not None:
                timer.cancel()
            self._data[namespace] = {}
            if self._write_to_disk(namespace, {}):
                self._dirty_namespaces.discard(namespace)
                return True
            if had_previous:
                self._data[namespace] = previous
            else:
                self._data.pop(namespace, None)
            return False

    def all(self, namespace: str) -> Dict[str, Any]:
        """Return a copy of all config for a namespace."""
        return self.load(namespace)
