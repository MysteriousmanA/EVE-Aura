"""
预设管理器 — 保存 & 恢复小窗布局。

- **WindowPresetEntry**：单个小窗的布局记录（源窗口标题、区域名、尺寸、位置）
- **Preset**：一组 WindowPresetEntry 的命名集合
- **预设持久化**：通过 ``settings_bridge`` 存储在 ConfigManager 中
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .settings_bridge import get_settings


@dataclass
class WindowPresetEntry:
    """记录一个小窗的完整布局状态。"""

    source_title: str = ""      # 源窗口标题，如 "EVE - MysteriousmanA"
    region_name: str = ""       # StoredRegion.name；空字符串 = 完整窗口
    width: int = 320
    height: int = 240
    x: int = 0
    y: int = 0
    is_black: bool = False      # True = 黑窗预设（无源窗口），恢复时直接以黑窗显示

    def to_dict(self) -> dict:
        return {
            "source_title": self.source_title,
            "region_name": self.region_name,
            "width": self.width,
            "height": self.height,
            "x": self.x,
            "y": self.y,
            "is_black": self.is_black,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "WindowPresetEntry":
        return cls(
            source_title=d.get("source_title", ""),
            region_name=d.get("region_name", ""),
            width=d.get("width", 320),
            height=d.get("height", 240),
            x=d.get("x", 0),
            y=d.get("y", 0),
            is_black=bool(d.get("is_black", False)),
        )


@dataclass
class Preset:
    """命名的小窗布局预设。"""

    name: str
    entries: List[WindowPresetEntry] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "entries": [e.to_dict() for e in self.entries],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Preset":
        return cls(
            name=d.get("name", "未命名"),
            entries=[WindowPresetEntry.from_dict(e) for e in d.get("entries", [])],
        )


# ── persistent CRUD ─────────────────────────────────────────────────


def load_all_presets() -> List[Preset]:
    """加载所有已保存的预设。"""
    data = get_settings().saved_presets
    return [Preset.from_dict(d) for d in data]


def save_preset(preset: Preset) -> None:
    """
    保存或覆盖预设。

    如果已存在同名预设，覆盖之；否则追加。
    """
    settings = get_settings()
    presets = settings.saved_presets

    new_data = preset.to_dict()

    # 查找并替换同名预设
    for i, d in enumerate(presets):
        if d.get("name") == preset.name:
            presets[i] = new_data
            break
    else:
        presets.append(new_data)

    settings.saved_presets = presets
    settings.save()


def delete_preset(name: str) -> None:
    """按名称删除预设。"""
    settings = get_settings()
    presets = settings.saved_presets
    settings.saved_presets = [d for d in presets if d.get("name") != name]
    settings.save()


# ── 命名辅助 ────────────────────────────────────────────────────────


def auto_generate_preset_name(entries: List[WindowPresetEntry]) -> str:
    """
    从窗口标题中自动提取角色名作为预设名称。

    例如：["EVE - Alice", "EVE - Bob"] → "Alice + Bob"
    """
    names: List[str] = []
    seen: set = set()

    for entry in entries:
        title = entry.source_title
        if title.startswith("EVE - "):
            name = title[6:].strip()
            if name and name not in seen:
                names.append(name)
                seen.add(name)

    if names:
        return " + ".join(names)
    return "预设"
