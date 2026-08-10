# -*- coding: utf-8 -*-
import json
import os
import re
import tkinter as tk
from .paths import get_cache_dir
from eve_aura.utils.safe import safe_call


REGION_CACHE_FILE = "ZoneCache.json"
LEGACY_REGION_FILE = "ZoneCache.txt"


def _cache_path(app):
    return os.path.join(get_cache_dir(app), REGION_CACHE_FILE)


def _legacy_path(app):
    return os.path.join(get_cache_dir(app), LEGACY_REGION_FILE)


def _safe_set_entry(entry, text: str):
    if entry is None:
        return
    if not safe_call(entry.winfo_exists):
        return
    safe_call(entry.delete, 0, tk.END)
    safe_call(entry.insert, 0, text)


def _format_region_text(region):
    if not region:
        return ""
    x, y, w, h = region
    return f"(x1={x}, y1={y}, x2={x + w}, y2={y + h}, {w}x{h})"


def _parse_region_from_text(text: str):
    # 支持负坐标：主屏幕左侧/上方的副屏在虚拟屏幕坐标系中坐标为负值
    pattern = r"x1=(-?\d+),\s*y1=(-?\d+),\s*x2=(-?\d+),\s*y2=(-?\d+),\s*(\d+)x(\d+)"
    match = re.search(pattern, text)
    if not match:
        return None
    x1 = int(match.group(1))
    y1 = int(match.group(2))
    x2 = int(match.group(3))
    y2 = int(match.group(4))
    w = int(match.group(5))
    h = int(match.group(6))
    if (x2 - x1 != w) or (y2 - y1 != h):
        return None
    return x1, y1, w, h


def _migrate_legacy_txt(app):
    legacy_path = _legacy_path(app)
    if not os.path.exists(legacy_path):
        return None

    try:
        with open(legacy_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception:
        return None

    region = None
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if region is None:
            region = _parse_region_from_text(line)
        if region is not None:
            break

    if region is None:
        return None

    data = {
        "capture_region": list(region),
        "reverse_capture_region": None,
    }

    def _write_migrated():
        with open(_cache_path(app), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    safe_call(_write_migrated)

    return data


def load_region_from_cache(app):
    cache_path = _cache_path(app)
    if not os.path.exists(cache_path):
        data = _migrate_legacy_txt(app)
        if data is None:
            return
    else:
        data = None

    try:
        if data is None:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
    except Exception as e:
        app.log_message(f"加载区域缓存文件出错: {str(e)}")
        return

    try:
        region = data.get("capture_region") if isinstance(data, dict) else None
        reverse_region = data.get("reverse_capture_region") if isinstance(data, dict) else None

        if region and isinstance(region, (list, tuple)) and len(region) == 4:
            x, y, w, h = map(int, region)
            app.capture_region = (x, y, w, h)
            _safe_set_entry(getattr(app, "region_text", None), _format_region_text(app.capture_region))
            app.log_message(f"已从缓存文件加载正向区域: ({x}, {y}, {w}x{h})")

        if reverse_region and isinstance(reverse_region, (list, tuple)) and len(reverse_region) == 4:
            x, y, w, h = map(int, reverse_region)
            app.reverse_capture_region = (x, y, w, h)
            _safe_set_entry(getattr(app, "reverse_region_text", None), _format_region_text(app.reverse_capture_region))
            app.log_message(f"已从缓存文件加载反预警区域: ({x}, {y}, {w}x{h})")

        # NOTE: The main window size/position persistence is now owned by the
        # ApplicationShell (see shell_config.json / window_geometry). The old
        # ``window_size`` field here only carried size (no position) and its
        # ``root.geometry("WxH")`` application overwrote the Shell's restored
        # placement, so we deliberately no longer apply it from this cache.
    except Exception as e:
        app.log_message(f"应用区域缓存时出错: {str(e)}")


def save_region_to_cache(app, x, y, w, h, reverse=False):
    """保存区域到缓存。reverse=True 时保存反预警区域。

    主窗口的尺寸/位置持久化由 ApplicationShell 统一负责
    (shell_config.json / window_geometry),此处只管捕捉区域。
    """
    cache_path = _cache_path(app)
    try:
        # 保留已有的两个区域
        existing = {}
        if os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    existing = json.load(f)
            except Exception:
                pass

        key = "reverse_capture_region" if reverse else "capture_region"
        data = {
            "capture_region": existing.get("capture_region"),
            "reverse_capture_region": existing.get("reverse_capture_region"),
        }
        data[key] = [int(x), int(y), int(w), int(h)]
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        app.log_message(f"区域已保存到缓存文件: {cache_path}")
    except Exception as e:
        app.log_message(f"保存区域到缓存文件时出错: {str(e)}")
