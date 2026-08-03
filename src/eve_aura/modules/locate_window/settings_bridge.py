"""Bridge: OnTopReplica Settings API backed by EVE-Aura ConfigManager.

Drop-in replacement for the original `ontopreplica.settings` module.
All settings are persisted via EVE-Aura's thread-safe ConfigManager under
the ``"locate_window"`` namespace.
"""

from __future__ import annotations

from typing import List, Optional, TYPE_CHECKING

from .models import StoredRegion, ThumbnailRegion

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell

# ── Defaults ────────────────────────────────────────────────────────

DEFAULTS = {
    "language": "en",
    "restore_last_window": False,
    "restore_size_and_position": False,
    "restore_last_show_chrome": True,
    "restore_last_position": None,   # [x, y] or None
    "restore_last_size": None,       # [w, h] or None
    "restore_last_window_title": "",
    "restore_last_window_hwnd": 0,
    "restore_last_window_class": "",
    "fullscreen_mode": "standard",
    "window_title_regex": "EVE -",
    "saved_regions": [],             # List[dict]
    "saved_region_names": [],        # List[str]
    "saved_presets": [],             # List[dict] — 预设布局
    "saved_black_size_presets": [],  # List[dict] — 黑窗尺寸预设
}

# Reference to ApplicationShell (set by module.install)
_shell: Optional["ApplicationShell"] = None


def _init(shell: "ApplicationShell") -> None:
    """Initialize the bridge with an ApplicationShell reference.

    Must be called once in ``module.install()`` before any consumer code
    calls ``get_settings()``.
    """
    global _shell
    _shell = shell


def _cfg():
    """Shortcut to ConfigManager (raises if not initialized)."""
    if _shell is None:
        raise RuntimeError("settings_bridge not initialized — call _init(shell) first")
    return _shell.config_manager


# ── Settings class (drop-in replacement) ────────────────────────────

class Settings:
    """Drop-in replacement for OnTopReplica's Settings class.

    Backed by EVE-Aura's ConfigManager (namespace = ``"locate_window"``).
    """

    NAMESPACE = "locate_window"

    def __init__(self) -> None:
        self._loaded = False

    def _ensure_loaded(self) -> None:
        """Seed defaults on first access (idempotent)."""
        if self._loaded:
            return
        self._loaded = True
        cfg = _cfg()
        existing = cfg.all(self.NAMESPACE)
        if not existing:
            cfg.save(self.NAMESPACE, dict(DEFAULTS))

    def save(self) -> None:
        """Flush pending writes to disk."""
        _cfg().flush(self.NAMESPACE)

    # ── language ────────────────────────────────────────────────

    @property
    def language(self) -> str:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "language", "en")

    @language.setter
    def language(self, value: str) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "language", value)

    # ── restore_last_window ─────────────────────────────────────

    @property
    def restore_last_window(self) -> bool:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "restore_last_window", False)

    @restore_last_window.setter
    def restore_last_window(self, value: bool) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "restore_last_window", value)

    # ── restore_size_and_position ───────────────────────────────

    @property
    def restore_size_and_position(self) -> bool:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "restore_size_and_position", False)

    @restore_size_and_position.setter
    def restore_size_and_position(self, value: bool) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "restore_size_and_position", value)

    # ── restore_last_show_chrome ────────────────────────────────

    @property
    def restore_last_show_chrome(self) -> bool:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "restore_last_show_chrome", True)

    @restore_last_show_chrome.setter
    def restore_last_show_chrome(self, value: bool) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "restore_last_show_chrome", value)

    # ── restore_last_position ───────────────────────────────────

    @property
    def restore_last_position(self):
        """Returns (x, y) tuple or None."""
        self._ensure_loaded()
        v = _cfg().get(self.NAMESPACE, "restore_last_position")
        if v and isinstance(v, list) and len(v) == 2:
            return (v[0], v[1])
        return None

    @restore_last_position.setter
    def restore_last_position(self, value) -> None:
        self._ensure_loaded()
        if value is not None:
            _cfg().set(self.NAMESPACE, "restore_last_position", [value[0], value[1]])
        else:
            _cfg().set(self.NAMESPACE, "restore_last_position", None)

    # ── restore_last_size ───────────────────────────────────────

    @property
    def restore_last_size(self):
        """Returns (w, h) tuple or None."""
        self._ensure_loaded()
        v = _cfg().get(self.NAMESPACE, "restore_last_size")
        if v and isinstance(v, list) and len(v) == 2:
            return (v[0], v[1])
        return None

    @restore_last_size.setter
    def restore_last_size(self, value) -> None:
        self._ensure_loaded()
        if value is not None:
            _cfg().set(self.NAMESPACE, "restore_last_size", [value[0], value[1]])
        else:
            _cfg().set(self.NAMESPACE, "restore_last_size", None)

    # ── restore_last_window_* ───────────────────────────────────

    @property
    def restore_last_window_title(self) -> str:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "restore_last_window_title", "")

    @restore_last_window_title.setter
    def restore_last_window_title(self, value: str) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "restore_last_window_title", value)

    @property
    def restore_last_window_hwnd(self) -> int:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "restore_last_window_hwnd", 0)

    @restore_last_window_hwnd.setter
    def restore_last_window_hwnd(self, value: int) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "restore_last_window_hwnd", value)

    @property
    def restore_last_window_class(self) -> str:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "restore_last_window_class", "")

    @restore_last_window_class.setter
    def restore_last_window_class(self, value: str) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "restore_last_window_class", value)

    # ── window_title_regex ──────────────────────────────────────

    @property
    def window_title_regex(self) -> str:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "window_title_regex", "")

    @window_title_regex.setter
    def window_title_regex(self, value: str) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "window_title_regex", value)

    # ── fullscreen_mode ─────────────────────────────────────────

    def get_fullscreen_mode(self) -> str:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "fullscreen_mode", "standard")

    def set_fullscreen_mode(self, value: str) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "fullscreen_mode", value)

    # ── saved_regions ───────────────────────────────────────────

    @property
    def saved_regions(self) -> List[StoredRegion]:
        self._ensure_loaded()
        data = _cfg().get(self.NAMESPACE, "saved_regions", [])
        return [StoredRegion.from_dict(r) for r in data]

    @saved_regions.setter
    def saved_regions(self, value: List[StoredRegion]) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "saved_regions", [r.to_dict() for r in value])

    def add_saved_region(self, region: StoredRegion) -> None:
        regions = self.saved_regions
        regions = [r for r in regions if r.name != region.name]
        regions.append(region)
        self.saved_regions = regions

    def remove_saved_region(self, name: str) -> None:
        regions = self.saved_regions
        self.saved_regions = [r for r in regions if r.name != name]

    # ── saved_region_names ──────────────────────────────────────

    @property
    def saved_region_names(self) -> List[str]:
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "saved_region_names", [])

    @saved_region_names.setter
    def saved_region_names(self, value: List[str]) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "saved_region_names", value)


    # ── saved_presets ─────────────────────────────────────────────

    @property
    def saved_presets(self) -> List[dict]:
        """Return the raw list of preset dictionaries."""
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "saved_presets", [])

    @saved_presets.setter
    def saved_presets(self, value: List[dict]) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "saved_presets", value)

    # ── saved_black_size_presets ─────────────────────────────────

    @property
    def saved_black_size_presets(self) -> List[dict]:
        """Return the list of black window size presets.

        Each entry is a dict: {"name": str, "width": int, "height": int,
                                "x": int, "y": int}
        """
        self._ensure_loaded()
        return _cfg().get(self.NAMESPACE, "saved_black_size_presets", [])

    @saved_black_size_presets.setter
    def saved_black_size_presets(self, value: List[dict]) -> None:
        self._ensure_loaded()
        _cfg().set(self.NAMESPACE, "saved_black_size_presets", value)

    def add_black_size_preset(self, name: str, width: int, height: int,
                               x: int, y: int) -> None:
        presets = self.saved_black_size_presets
        presets = [p for p in presets if p.get("name") != name]
        presets.append({
            "name": name,
            "width": int(width),
            "height": int(height),
            "x": int(x),
            "y": int(y),
        })
        self.saved_black_size_presets = presets

    def remove_black_size_preset(self, name: str) -> None:
        presets = self.saved_black_size_presets
        self.saved_black_size_presets = [
            p for p in presets if p.get("name") != name
        ]


# ── Singleton ───────────────────────────────────────────────────────

_app_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get the global Settings singleton (matching the original API)."""
    global _app_settings
    if _app_settings is None:
        _app_settings = Settings()
    return _app_settings
