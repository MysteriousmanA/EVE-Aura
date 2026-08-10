# -*- coding: utf-8 -*-
"""Persistence for the music_player module.

Stores the ordered list of audio file paths currently in the playlist
and the user's preferred volume in ``cache/music.json`` so both survive
restarts.

Only the raw paths are persisted — never the audio bytes themselves.
The file format is::

    {"tracks": ["C:/music/song.mp3", "D:/music/track2.mp3", ...],
     "volume": 0.7}
"""

from __future__ import annotations

import json
import logging
import os
from typing import List

from eve_aura.services.config_manager import default_cache_dir


logger = logging.getLogger(__name__)

CACHE_FILENAME = "music.json"
SUPPORTED_EXTS = (".mp3", ".wav", ".ogg")


def _cache_path() -> str:
    return os.path.join(default_cache_dir(), CACHE_FILENAME)


def _read_json() -> dict:
    """Load and return the cache JSON as a dict (or {} on failure)."""
    path = _cache_path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        logger.warning("Failed to read %s", path, exc_info=True)
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(data: dict) -> bool:
    """Atomically write the cache JSON to disk."""
    path = _cache_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except OSError:
        logger.exception("Failed to create cache dir for %s", path)
        return False

    temporary = path + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
        return True
    except OSError:
        logger.exception("Failed to write %s", path)
        try:
            if os.path.exists(temporary):
                os.unlink(temporary)
        except OSError:
            pass
        return False


def load_tracks() -> List[str]:
    """Return the persisted ordered list of audio file paths."""
    data = _read_json()
    tracks = data.get("tracks", [])
    if not isinstance(tracks, list):
        return []
    return [item for item in tracks if isinstance(item, str) and item]


def load_volume(default: float = 0.7) -> float:
    """Return the persisted user volume (0.0–1.0), or ``default`` if none."""
    data = _read_json()
    volume = data.get("volume", default)
    if not isinstance(volume, (int, float)) or not (0.0 <= volume <= 1.0):
        return default
    return float(volume)


def save_tracks(tracks: List[str], volume: float | None = None) -> bool:
    """Persist the playlist (and optionally the volume) to ``cache/music.json``."""
    data = _read_json()
    clean = [item for item in tracks if isinstance(item, str) and item]
    data["tracks"] = clean
    if volume is not None:
        data["volume"] = max(0.0, min(1.0, float(volume)))
    return _write_json(data)


def save_volume(volume: float) -> bool:
    """Persist only the volume, leaving the playlist untouched."""
    data = _read_json()
    data["volume"] = max(0.0, min(1.0, float(volume)))
    return _write_json(data)


def expand_directory(path: str) -> List[str]:
    """Expand a single directory path to its supported audio files (sorted)."""
    if not os.path.isdir(path):
        return []
    try:
        names = sorted(os.listdir(path))
    except OSError:
        logger.warning("Cannot list directory %s", path, exc_info=True)
        return []
    files: List[str] = []
    for name in names:
        full = os.path.join(path, name)
        if os.path.isfile(full) and name.lower().endswith(SUPPORTED_EXTS):
            files.append(os.path.abspath(full))
    return files