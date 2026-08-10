# -*- coding: utf-8 -*-
"""zKillboard API client for the Threat Check module.

Endpoints used:
- ``/autocomplete/{name}/``  -> resolve a character name to a character ID
- ``/api/stats/characterID/{id}/`` -> fetch statistics incl. ``dangerRatio``

The public functions raise :class:`ZkbError` on any failure so the UI can
display a friendly message instead of a raw traceback.
"""

from __future__ import annotations

import gzip
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

BASE_URL = "https://zkillboard.com"
USER_AGENT = "EVE-Aura/0.1 (threat-check module; contact: local)"


class ZkbError(Exception):
    """Raised when a zKillboard request fails."""


class CharacterNotFoundError(ZkbError):
    """Raised when a character name cannot be resolved."""


def _get_json(path: str) -> Any:
    url = BASE_URL + path
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = response.read()
            if response.headers.get("Content-Encoding", "").lower() == "gzip":
                payload = gzip.decompress(payload)
            return json.loads(payload.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ZkbError(f"zKillboard 返回 HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise ZkbError(f"无法连接 zKillboard: {exc.reason}") from exc
    except TimeoutError as exc:
        raise ZkbError("请求 zKillboard 超时") from exc
    except json.JSONDecodeError as exc:
        raise ZkbError("zKillboard 返回了无法解析的数据") from exc


def resolve_character_id(name: str) -> int:
    """Resolve a character name to its character ID via autocomplete.

    The autocomplete endpoint returns a list of candidate entities; the
    first character-typed match is used. Raises CharacterNotFoundError
    when no character matches.
    """
    query = urllib.parse.quote(name.strip())
    data = _get_json(f"/autocomplete/{query}/")
    if not isinstance(data, list):
        raise CharacterNotFoundError(f"未找到角色：{name}")
    for item in data:
        if isinstance(item, dict) and item.get("type") == "character":
            return int(item["id"])
    raise CharacterNotFoundError(f"未找到角色：{name}")


def fetch_danger_ratio(character_id: int) -> int:
    """Return the all-time dangerRatio (0-100) for a character."""
    data = _get_json(f"/api/stats/characterID/{character_id}/")
    if not isinstance(data, dict):
        raise ZkbError("zKillboard 统计数据格式异常")
    ratio = data.get("dangerRatio")
    if ratio is None:
        raise ZkbError("统计数据中缺少 dangerRatio")
    return int(ratio)


def fetch_danger_ratio_by_name(name: str) -> tuple[str, int, int]:
    """Resolve a name and return ``(display_name, character_id, danger_ratio)``.

    ``display_name`` is the resolved character name from zKillboard, or the
    input name when it is missing.
    """
    character_id = resolve_character_id(name)
    stats = _get_json(f"/api/stats/characterID/{character_id}/")
    if not isinstance(stats, dict):
        raise ZkbError("zKillboard 统计数据格式异常")
    ratio = stats.get("dangerRatio")
    if ratio is None:
        raise ZkbError("统计数据中缺少 dangerRatio")
    display_name = stats.get("info", {}).get("name") or name
    return str(display_name), character_id, int(ratio)
