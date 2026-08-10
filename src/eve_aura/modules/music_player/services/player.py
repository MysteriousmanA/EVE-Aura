# -*- coding: utf-8 -*-
"""MP3 playback service backed by pygame.mixer.music.

The shared AudioService is used only to ensure pygame.mixer is initialized;
this service drives the dedicated music stream (pygame.mixer.music), which
is independent of the Sound-channel beeps used by alert modules.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import List, Optional

logger = logging.getLogger(__name__)


class Playlist:
    """In-memory ordered playlist of file paths."""

    def __init__(self) -> None:
        self._items: List[str] = []
        self._index = -1

    def __len__(self) -> int:
        return len(self._items)

    @property
    def items(self) -> List[str]:
        return list(self._items)

    @property
    def index(self) -> int:
        return self._index

    def add(self, path: str) -> int:
        path = os.path.abspath(path)
        self._items.append(path)
        if self._index < 0:
            self._index = 0
        return len(self._items) - 1

    def remove(self, index: int) -> None:
        if 0 <= index < len(self._items):
            self._items.pop(index)
            if not self._items:
                self._index = -1
            elif index < self._index:
                self._index -= 1
            elif index == self._index and self._index >= len(self._items):
                self._index = len(self._items) - 1

    def clear(self) -> None:
        self._items.clear()
        self._index = -1

    def current(self) -> Optional[str]:
        if 0 <= self._index < len(self._items):
            return self._items[self._index]
        return None

    def select(self, index: int) -> Optional[str]:
        if 0 <= index < len(self._items):
            self._index = index
            return self._items[index]
        return None

    def next(self) -> Optional[str]:
        if not self._items:
            return None
        self._index = (self._index + 1) % len(self._items)
        return self._items[self._index]

    def previous(self) -> Optional[str]:
        if not self._items:
            return None
        self._index = (self._index - 1) % len(self._items)
        return self._items[self._index]

    def move(self, source: int, target: int) -> None:
        """Move the item at ``source`` to ``target`` (0-based, clamped)."""
        if source == target or not self._items:
            return
        if not (0 <= source < len(self._items)):
            return
        target = max(0, min(len(self._items) - 1, target))
        item = self._items.pop(source)
        self._items.insert(target, item)
        # Keep the current track cursor pointing at the same item.
        if source == self._index:
            self._index = target
        elif source < self._index <= target:
            self._index -= 1
        elif target < self._index < source:
            self._index += 1

    def random_index(self, exclude_current: bool = True) -> Optional[int]:
        """Return a random index, optionally excluding the current one."""
        import random as _random

        if not self._items:
            return None
        if len(self._items) == 1:
            return 0
        if exclude_current and 0 <= self._index < len(self._items):
            candidates = [i for i in range(len(self._items)) if i != self._index]
        else:
            candidates = list(range(len(self._items)))
        return _random.choice(candidates)


class Player:
    """Wraps pygame.mixer.music for MP3 playback with a playlist."""

    def __init__(self, audio_service) -> None:
        self._audio = audio_service
        self._lock = threading.Lock()
        self._playlist = Playlist()
        self._playing = False
        self._paused = False
        self._volume = 0.7
        self._on_track_end = None
        # pygame.mixer.music.get_pos() returns time since the last play()
        # call, NOT the absolute media position. When we seek via
        # play(start=N), get_pos() resets to 0 while audio actually plays
        # from N. We add this offset to get_pos() to report the true
        # media position.
        self._pos_offset = 0.0
        # Cache of track durations keyed by (path, mtime). Decoding a
        # whole MP3 just to read its length is expensive — we keep the
        # result in memory (a few floats) so repeated plays / single-
        # loop replays don't re-decode each time.
        self._duration_cache: dict[tuple[str, float], float] = {}

    @property
    def playlist(self) -> Playlist:
        return self._playlist

    @property
    def volume(self) -> float:
        return self._volume

    @volume.setter
    def volume(self, value: float) -> None:
        self._volume = max(0.0, min(1.0, float(value)))
        self._apply_volume()

    def set_on_track_end(self, callback) -> None:
        self._on_track_end = callback

    # ── internal helpers ──────────────────────────────────────────

    def _ensure_mixer(self) -> bool:
        if self._audio is None:
            return False
        return bool(self._audio.initialize())

    def _apply_volume(self) -> None:
        try:
            import pygame

            pygame.mixer.music.set_volume(self._volume)
        except Exception:
            logger.debug("set_volume failed", exc_info=True)

    def _load_current(self) -> bool:
        path = self._playlist.current()
        if not path or not os.path.isfile(path):
            return False
        try:
            import pygame

            pygame.mixer.music.load(path)
            self._apply_volume()
            # Fresh load: position counts from the start of the track.
            self._pos_offset = 0.0
            return True
        except Exception:
            logger.exception("Failed to load %s", path)
            return False

    # ── public API ────────────────────────────────────────────────

    def is_playing(self) -> bool:
        return self._playing and not self._paused

    def is_paused(self) -> bool:
        return self._paused

    def current_path(self) -> Optional[str]:
        return self._playlist.current()

    def play(self) -> bool:
        with self._lock:
            if not self._ensure_mixer():
                return False
            if self._paused:
                import pygame

                pygame.mixer.music.unpause()
                self._paused = False
                self._playing = True
                return True
            if not self._load_current():
                return False
            try:
                import pygame

                pygame.mixer.music.play()
                self._playing = True
                self._paused = False
                return True
            except Exception:
                logger.exception("play() failed")
                return False

    def pause(self) -> None:
        with self._lock:
            if not self._playing or self._paused:
                return
            try:
                import pygame

                pygame.mixer.music.pause()
                self._paused = True
            except Exception:
                logger.debug("pause failed", exc_info=True)

    def stop(self) -> None:
        with self._lock:
            try:
                import pygame

                pygame.mixer.music.stop()
            except Exception:
                logger.debug("stop failed", exc_info=True)
            self._playing = False
            self._paused = False

    def next_track(self) -> bool:
        self.stop()
        self._playlist.next()
        return self.play()

    def previous_track(self) -> bool:
        self.stop()
        self._playlist.previous()
        return self.play()

    def select(self, index: int) -> bool:
        self.stop()
        self._playlist.select(index)
        return self.play()

    def tell_track_end(self) -> None:
        """Called by the UI poller when the stream ended naturally."""
        with self._lock:
            self._playing = False
            self._paused = False
        if self._on_track_end is not None:
            try:
                self._on_track_end()
            except Exception:
                logger.debug("on_track_end callback failed", exc_info=True)

    def shutdown(self) -> None:
        self.stop()

    # ── query helpers (UI poll) ──────────────────────────────────

    def get_position(self) -> Optional[float]:
        """Return current media position in seconds (seek-aware)."""
        try:
            import pygame

            raw = pygame.mixer.music.get_pos()
            if raw is None or raw < 0:
                return None
            return raw / 1000.0 + self._pos_offset
        except Exception:
            return None

    def seek(self, seconds: float) -> None:
        """Jump to ``seconds`` within the current track.

        ``pygame.mixer.music.set_pos`` only works for OGG / MOD formats
        and silently does nothing for MP3.  The reliable cross-format
        approach is to (re)start playback at the requested position
        via the ``start`` parameter of ``play``.  Because ``get_pos``
        resets to 0 after a fresh ``play`` call, we record the seek
        offset so :meth:`get_position` can still report the true media
        position.
        """
        path = self._playlist.current()
        if not path or not os.path.isfile(path):
            return
        try:
            import pygame

            was_paused = self._paused
            pygame.mixer.music.stop()
            pygame.mixer.music.load(path)
            self._apply_volume()
            pygame.mixer.music.play(start=float(seconds))
            # get_pos() now counts from 0; the true media position is
            # `seconds + get_pos()/1000`.
            self._pos_offset = float(seconds)
            self._playing = True
            self._paused = False
            if was_paused:
                pygame.mixer.music.pause()
                self._paused = True
                self._playing = True
        except Exception:
            logger.exception("seek to %.2fs failed", seconds)

    def get_duration(self) -> Optional[float]:
        """Return the duration (seconds) of the current track, if known.

        Decoding the whole file as a ``pygame.mixer.Sound`` just to read
        its length is expensive, so results are cached in memory keyed by
        ``(path, mtime)``. Repeated plays (notably single-loop replays)
        thus pay the decode cost only once per file — trading a handful
        of floats for a full MP3 decode on every track switch.
        """
        path = self._playlist.current()
        if not path or not os.path.isfile(path):
            return None
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            mtime = 0.0
        key = (path, mtime)
        cached = self._duration_cache.get(key)
        if cached is not None:
            return cached
        try:
            import pygame

            sound = pygame.mixer.Sound(path)
            duration = float(sound.get_length())
            self._duration_cache[key] = duration
            # Bound the cache so a very long playback session with many
            # unique files doesn't grow it without limit (keep last 128).
            if len(self._duration_cache) > 128:
                self._duration_cache.pop(next(iter(self._duration_cache)))
            return duration
        except Exception:
            logger.debug("get_duration failed", exc_info=True)
            return None