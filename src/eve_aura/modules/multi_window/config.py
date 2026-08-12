# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

THUMBNAIL_MINIMUM_SIZE = (100, 50)


def _pair(value: Any, default: tuple[int, int]) -> tuple[int, int]:
    if isinstance(value, dict):
        return (
            int(value.get("Width", value.get("X", default[0]))),
            int(value.get("Height", value.get("Y", default[1]))),
        )
    if isinstance(value, str):
        try:
            left, right = value.split(",", 1)
            return int(left.strip()), int(right.strip())
        except (ValueError, TypeError):
            return default
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        return int(value[0]), int(value[1])
    return default


def _geometry(value: Any) -> tuple[int, int, int, int] | None:
    if not isinstance(value, dict):
        return None
    try:
        result = tuple(int(value[key]) for key in ("X", "Y", "Width", "Height"))
        return result if result[2] > 0 and result[3] > 0 else None
    except (KeyError, TypeError, ValueError):
        return None


def _point_json(value: tuple[int, int]) -> dict[str, int | bool]:
    return {"IsEmpty": value == (0, 0), "X": value[0], "Y": value[1]}


def _size_json(value: tuple[int, int]) -> dict[str, int | bool]:
    return {"IsEmpty": value == (0, 0), "Width": value[0], "Height": value[1]}


@dataclass(slots=True)
class CycleGroup:
    description: str = ""
    forward_hotkeys: list[str] = field(default_factory=list)
    backward_hotkeys: list[str] = field(default_factory=list)
    clients_order: dict[int, str] = field(default_factory=dict)

    @classmethod
    def from_json(cls, data: Any) -> "CycleGroup":
        data = data if isinstance(data, dict) else {}
        order = data.get("ClientsOrder", {})
        return cls(
            str(data.get("Description", "")),
            list(data.get("ForwardHotkeys") or []),
            list(data.get("BackwardHotkeys") or []),
            {int(k): str(v) for k, v in order.items()} if isinstance(order, dict) else {},
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "Description": self.description,
            "ForwardHotkeys": self.forward_hotkeys,
            "BackwardHotkeys": self.backward_hotkeys,
            "ClientsOrder": {str(k): v for k, v in sorted(self.clients_order.items())},
        }


@dataclass(slots=True)
class ThumbnailConfiguration:
    config_version: int = 3
    cycle_groups: list[CycleGroup] = field(default_factory=list)
    per_client_highlight: dict[str, Any] = field(default_factory=dict)
    refresh_period: int = 500
    opacity: float = 0.5
    always_on_top: bool = True
    thumbnail_size: tuple[int, int] = (384, 216)
    minimum_size: tuple[int, int] = THUMBNAIL_MINIMUM_SIZE
    maximum_size: tuple[int, int] = (960, 540)
    snap_enabled: bool = True
    show_overlays: bool = True
    highlight_active: bool = True
    border_color: Any = "DarkGray"
    highlight_color: Any = "GreenYellow"
    highlight_thickness: int = 3
    title_font: dict[str, Any] = field(default_factory=lambda: {
        "Name": "Arial", "Style": 0, "Size": 14.25, "ForeColor": "Orange",
        "OutlineColor": "Black", "OutlineWidth": 3.0,
        "PositionOffsetFromLeft": 5, "PositionOffsetFromTop": 0,
    })
    login_location: tuple[int, int] = (5, 5)
    flat_layout: dict[str, tuple[int, int]] = field(default_factory=dict)
    disabled_thumbnails: dict[str, bool] = field(default_factory=dict)
    extras: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "ThumbnailConfiguration":
        data = copy.deepcopy(raw)
        known = {
            "ConfigVersion", "CycleGroups", "PerClientActiveClientHighlightColor",
            "ThumbnailRefreshPeriod", "ThumbnailsOpacity", "ShowThumbnailsAlwaysOnTop",
            "ThumbnailSize", "ThumbnailMinimumSize", "ThumbnailMaximumSize",
            "EnableThumbnailSnap", "ShowThumbnailOverlays", "EnableActiveClientHighlight",
            "InactiveClientBorderColor", "ActiveClientHighlightColor",
            "ActiveClientHighlightThickness", "TitleFontSettings", "LoginThumbnailLocation",
            "FlatLayout", "DisableThumbnail", "PreviewWindowGeometries",
            "ClientHotkey", "CycleGroup1ForwardHotkeys", "CycleGroup1BackwardHotkeys",
            "CycleGroup1ClientsOrder", "CycleGroup2ForwardHotkeys",
            "CycleGroup2BackwardHotkeys", "CycleGroup2ClientsOrder",
        }
        cfg = cls(
            config_version=int(data.get("ConfigVersion", 3)),
            cycle_groups=[CycleGroup.from_json(x) for x in data.get("CycleGroups", [])],
            per_client_highlight=dict(data.get("PerClientActiveClientHighlightColor") or {}),
            refresh_period=int(data.get("ThumbnailRefreshPeriod", 500)),
            opacity=float(data.get("ThumbnailsOpacity", 0.5)),
            always_on_top=bool(data.get("ShowThumbnailsAlwaysOnTop", True)),
            thumbnail_size=_pair(data.get("ThumbnailSize"), (384, 216)),
            maximum_size=_pair(data.get("ThumbnailMaximumSize"), (960, 540)),
            snap_enabled=bool(data.get("EnableThumbnailSnap", True)),
            show_overlays=bool(data.get("ShowThumbnailOverlays", True)),
            highlight_active=bool(data.get("EnableActiveClientHighlight", True)),
            border_color=data.get("InactiveClientBorderColor", "DarkGray"),
            highlight_color=data.get("ActiveClientHighlightColor", "GreenYellow"),
            highlight_thickness=int(data.get("ActiveClientHighlightThickness", 3)),
            title_font=dict(data.get("TitleFontSettings") or cls().title_font),
            login_location=_pair(data.get("LoginThumbnailLocation"), (5, 5)),
            disabled_thumbnails={str(k): bool(v) for k, v in (data.get("DisableThumbnail") or {}).items()},
            extras={k: v for k, v in data.items() if k not in known},
        )
        cfg.flat_layout = {str(k): _pair(v, (0, 0)) for k, v in (data.get("FlatLayout") or {}).items()}
        for name, value in (data.get("PreviewWindowGeometries") or {}).items():
            geometry = _geometry(value)
            if geometry:
                cfg.flat_layout.setdefault(str(name), geometry[:2])
        cfg._migrate(data)
        cfg.apply_restrictions()
        return cfg

    def _migrate(self, raw: dict[str, Any]) -> None:
        if self.config_version == 1 and not self.cycle_groups:
            for number in (1, 2):
                order: dict[int, str] = {}
                for client, raw_index in (raw.get(f"CycleGroup{number}ClientsOrder") or {}).items():
                    index = int(raw_index)
                    while index in order:
                        index += 1
                    order[index] = str(client)
                self.cycle_groups.append(CycleGroup(
                    f"迁移的循环组 {number}",
                    list(raw.get(f"CycleGroup{number}ForwardHotkeys") or []),
                    list(raw.get(f"CycleGroup{number}BackwardHotkeys") or []), order,
                ))
            self.config_version = 2
        if self.config_version < 3:
            grouped: dict[str, list[str]] = {}
            for client, hotkey in (raw.get("ClientHotkey") or {}).items():
                grouped.setdefault(str(hotkey), []).append(str(client))
            for hotkey, clients in grouped.items():
                description = "ClientHk - " + ", ".join(x.removeprefix("EVE - ") for x in clients)
                if all(group.description != description for group in self.cycle_groups):
                    self.cycle_groups.append(CycleGroup(
                        description, [hotkey], [], {i + 1: name for i, name in enumerate(clients)}
                    ))
            self.config_version = 3

    def apply_restrictions(self) -> None:
        self.minimum_size = THUMBNAIL_MINIMUM_SIZE
        self.refresh_period = max(300, min(1000, self.refresh_period))
        self.opacity = max(0.2, min(1.0, self.opacity))
        self.highlight_thickness = max(1, min(6, self.highlight_thickness))
        min_w, min_h = self.minimum_size
        max_w, max_h = self.maximum_size
        self.thumbnail_size = (
            max(min_w, min(max_w, self.thumbnail_size[0])),
            max(min_h, min(max_h, self.thumbnail_size[1])),
        )
        try:
            self.title_font["Size"] = max(6, min(72, float(self.title_font.get("Size", 14.25))))
        except (TypeError, ValueError):
            self.title_font["Size"] = 14.25

    def get_thumbnail_location(self, client: str, default: tuple[int, int]) -> tuple[int, int]:
        return self.flat_layout.get(client, default)

    def set_thumbnail_location(self, client: str, location: tuple[int, int]) -> None:
        self.flat_layout[client] = location

    def is_disabled(self, client: str) -> bool:
        return self.disabled_thumbnails.get(client, False)

    def to_dict(self) -> dict[str, Any]:
        result = dict(self.extras)
        result.update({
            "ConfigVersion": self.config_version,
            "CycleGroups": [x.to_json() for x in self.cycle_groups],
            "PerClientActiveClientHighlightColor": self.per_client_highlight,
            "ThumbnailRefreshPeriod": self.refresh_period,
            "ThumbnailsOpacity": self.opacity,
            "ShowThumbnailsAlwaysOnTop": self.always_on_top,
            "ThumbnailSize": _size_json(self.thumbnail_size),
            "ThumbnailMinimumSize": _size_json(self.minimum_size),
            "ThumbnailMaximumSize": _size_json(self.maximum_size),
            "EnableThumbnailSnap": self.snap_enabled,
            "ShowThumbnailOverlays": self.show_overlays,
            "EnableActiveClientHighlight": self.highlight_active,
            "InactiveClientBorderColor": self.border_color,
            "ActiveClientHighlightColor": self.highlight_color,
            "ActiveClientHighlightThickness": self.highlight_thickness,
            "TitleFontSettings": self.title_font,
            "LoginThumbnailLocation": _point_json(self.login_location),
            "FlatLayout": {name: _point_json(point) for name, point in self.flat_layout.items()},
            "DisableThumbnail": self.disabled_thumbnails,
        })
        return result


def load_legacy_profile(path: Path) -> dict[str, Any] | None:
    """Read an EVE-O Preview profile without modifying the source file."""
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, TypeError):
        return None
    return value if isinstance(value, dict) else None
