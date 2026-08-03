# -*- coding: utf-8 -*-
import os
import json
import sys


def _default_region():
    return {
        "blackness_ranges": [[65.0, 80.0]],  # 黑度范围列表，黑度处于任一范围内触发警报
        "interval": 4.0,                      # 检测周期（秒）
        "alert_count": 2,                     # 提醒次数（1-5），超过后不再发声
        "preview_white": False,
        "capture_region": None,
        "enabled": True,
    }


def _default_regions():
    return [_default_region() for _ in range(1)]


def _coerce_region_value(key, raw_value):
    try:
        # 兼容旧版 key
        if key in ("color_threshold",):
            return None  # 已废弃，不再使用
        if key in ("count_threshold",):
            return None  # 已废弃，不再使用
        if key == "blackness_threshold":
            # 旧版 key — 迁移为 blackness_ranges
            val = float(raw_value)
            return None  # 由 load_cache 迁移处理
        if key == "blackness_ranges":
            if isinstance(raw_value, list) and len(raw_value) > 0:
                cleaned = []
                for r in raw_value:
                    if isinstance(r, (list, tuple)) and len(r) == 2:
                        lo, hi = float(r[0]), float(r[1])
                        if 0.0 <= lo < hi <= 100.0:
                            cleaned.append([lo, hi])
                return cleaned if cleaned else None
            return None
        if key == "alert_count":
            val = int(raw_value)
            return max(1, min(5, val))
        if key == "interval":
            val = float(raw_value)
            return max(0.1, min(10.0, val))
        if key == "preview_white":
            return bool(raw_value)
        if key == "capture_region":
            if raw_value and isinstance(raw_value, (list, tuple)) and len(raw_value) == 4:
                region = tuple(map(int, raw_value))
                if all(v >= 0 for v in region) and region[2] > 30 and region[3] > 30:
                    return region
            return None
        if key == "enabled":
            return bool(raw_value)
    except (ValueError, TypeError):
        return None
    return None


def _get_eve_aura_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def get_cache_file_path():
    """获取缓存路径"""
    try:
        cache_dir = os.path.join(_get_eve_aura_dir(), "cache")
        os.makedirs(cache_dir, exist_ok=True)
        cache_path = os.path.join(cache_dir, "rathelper_cache.json")
        print(f" 缓存路径 {cache_path}")
        return cache_path
    except Exception as e:
        print(f" 获取路径失败: {e}")
        return os.path.join(os.getcwd(), "rathelper_cache.json")


def _legacy_candidates():
    base_dir = _get_eve_aura_dir()
    module_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    return [
        os.path.join(base_dir, "cache", "cache.json"),
        os.path.join(base_dir, "cache", "cache.txt"),
        os.path.join(module_dir, "cache", "cache.json"),
        os.path.join(module_dir, "cache.json"),
        os.path.join(module_dir, "cache.txt"),
    ]


def migrate_legacy_cache():
    for legacy_path in _legacy_candidates():
        if not os.path.exists(legacy_path):
            continue
        try:
            with open(legacy_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if not content:
                    continue
                data = json.loads(content)
            if isinstance(data, list):
                save_cache(data)
                return data
        except Exception as e:
            print(f" 旧缓存迁移失败: {e}")
    return None


def _migrate_old_keys(region_data):
    """将旧版缓存 key 迁移为新版。

    旧版: color_threshold (0-255), count_threshold (1-10000), blackness_threshold (1-100%)
    新版: blackness_ranges ([[lo, hi], ...])
    """
    if "blackness_ranges" not in region_data:
        # 从旧版 blackness_threshold 迁移：转为单一范围 [threshold-10, threshold+10]
        old_threshold = region_data.get("blackness_threshold", None)
        if old_threshold is not None:
            t = float(old_threshold)
            lo = max(50.0, t - 10.0)
            hi = min(100.0, t + 10.0)
            region_data["blackness_ranges"] = [[lo, hi]]
        else:
            region_data["blackness_ranges"] = _default_region()["blackness_ranges"]
    # 移除不再使用的旧 key
    for old_key in ("color_threshold", "count_threshold", "blackness_threshold"):
        region_data.pop(old_key, None)
    return region_data


def save_cache(regions_data, show_overlay=None):
    """保存缓存（包含区域配置和蓝框显示状态）"""
    cache_path = get_cache_file_path()
    try:
        # 清理旧字段
        cleaned = []
        for r in regions_data:
            rc = dict(r)
            rc.pop("color_threshold", None)
            rc.pop("count_threshold", None)
            rc.pop("blackness_threshold", None)
            cleaned.append(rc)
        payload = {"regions": cleaned}
        if show_overlay is not None:
            payload["show_overlay"] = bool(show_overlay)
        with open(cache_path, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f" 已保存 {cache_path}")
        return True
    except Exception as e:
        print(f" 保存失败: {e}")
        return False


def load_cache():
    """加载缓存，返回 {"regions": [...], "show_overlay": bool}"""
    cache_path = get_cache_file_path()
    default_regions = _default_regions()
    default_result = {"regions": default_regions, "show_overlay": True}

    if not os.path.exists(cache_path):
        migrated = migrate_legacy_cache()
        if isinstance(migrated, list) and len(migrated) >= 1:
            # 旧版 6 区域缓存 → 只取第一个
            migrated = [_migrate_old_keys(migrated[0])]
            return {"regions": migrated, "show_overlay": True}
        print(f" 缓存 {cache_path} 不存在，使用默认配置")
        save_cache(default_regions, show_overlay=True)
        return default_result

    try:
        with open(cache_path, 'r', encoding='utf-8') as f:
            content = f.read().strip()
            if not content:
                raise ValueError("缓存为空")
            data = json.loads(content)

        # 兼容旧格式（纯数组）
        if isinstance(data, list):
            regions_data = data
            show_overlay = True
        else:
            regions_data = data.get("regions", [])
            show_overlay = data.get("show_overlay", True)

        if not isinstance(regions_data, list) or len(regions_data) < 1:
            print(" 缓存格式不正确，使用默认配置")
            save_cache(default_regions, show_overlay=True)
            return default_result

        # 旧版 6 区域缓存 → 只取第一个
        valid_data = []
        region_data = _migrate_old_keys(dict(regions_data[0]))
        valid_region = _default_region()
        for key in valid_region.keys():
            if key in region_data:
                coerced = _coerce_region_value(key, region_data[key])
                if coerced is not None or key in ("capture_region", "preview_white", "enabled"):
                    valid_region[key] = coerced
        valid_data.append(valid_region)

        print(f" 已加载缓存 {cache_path}")
        return {"regions": valid_data, "show_overlay": bool(show_overlay)}

    except json.JSONDecodeError:
        print(f" 缓存 JSON 格式错误，使用默认配置")
        save_cache(default_regions, show_overlay=True)
        return default_result
    except Exception as e:
        print(f" 读取缓存失败: {e}，使用默认配置")
        save_cache(default_regions, show_overlay=True)
        return default_result
