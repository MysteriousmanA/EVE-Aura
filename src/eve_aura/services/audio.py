"""Unified audio service for EVE-Aura.

Consolidates pygame audio initialization and sound generation / playback
that was previously duplicated across LOCALALERT/services/audio.py and
RATHELPER/services/audio.py.
"""

from __future__ import annotations

import math
import logging
import threading
import time
from typing import Optional

import numpy as np

from eve_aura.services.concurrency import ManagedThreadPool
from eve_aura.utils.safe import safe_call


logger = logging.getLogger(__name__)


# ── Process-wide fire-and-forget audio pool ────────────────────────
#
# Audio playback in EVE-Aura is invoked from multiple call sites
# (rat_helper per-region alert, rat_helper test-sound button, etc.).
# Previously each call created a fresh `threading.Thread(daemon=True)`,
# which made shutdown unreliable: closing the app while a beep was
# playing left pygame mixer handles dangling and produced ghost
# threads.  A bounded ManagedThreadPool gives us:
#   * a hard cap on concurrent plays (prevents thread storms on
#     repeated black-level rises during heavy combat);
#   * a clean shutdown path so pygame.mixer.quit() can run after all
#     in-flight plays have drained.
_AUDIO_POOL: Optional[ManagedThreadPool] = None
_AUDIO_POOL_LOCK = threading.Lock()


def _get_audio_pool() -> ManagedThreadPool:
    global _AUDIO_POOL
    if _AUDIO_POOL is None:
        with _AUDIO_POOL_LOCK:
            if _AUDIO_POOL is None:
                _AUDIO_POOL = ManagedThreadPool(max_workers=2, name="audio")
    return _AUDIO_POOL


def shutdown_audio_pool(wait: bool = True, timeout: float = 5.0) -> bool:
    """Stop the fire-and-forget audio pool. Safe to call multiple times."""
    global _AUDIO_POOL
    with _AUDIO_POOL_LOCK:
        pool = _AUDIO_POOL
        _AUDIO_POOL = None
    if pool is None:
        return True
    return pool.shutdown(wait=wait, timeout=timeout)


class AudioService:
    """Manages pygame audio lifecycle and provides alert-sound playback.

    A single instance is shared across all modules — no need for each
    module to init/quit pygame mixer independently.

    Usage:
        audio = AudioService()
        audio.initialize()
        audio.play_alert()
        audio.play_continuous(duration=5)
        audio.shutdown()
    """

    def __init__(self):
        self._initialized = False
        self._pygame = None
        self._lock = threading.Lock()

    # ── lifecycle ──────────────────────────────────────────────────

    def initialize(self) -> bool:
        """Init pygame mixer. Safe to call from multiple threads."""
        with self._lock:
            if (
                self._initialized
                and self._pygame is not None
                and self._pygame.mixer.get_init()
            ):
                return True
            self._initialized = False

            try:
                import pygame
                self._pygame = pygame
            except Exception:
                logger.exception("pygame import failed")
                return False

            try:
                if self._pygame.mixer.get_init():
                    self._initialized = True
                    return True
                # A larger mixer buffer trades a little memory and latency for a big
                # drop in audio-thread wakeups (and therefore CPU).  pygame's
                # default is 4096; 512 forced ~8x more frequent fills.
                self._pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=4096)
                self._initialized = True
                return True
            except Exception:
                logger.exception("pygame mixer initialization failed")
                return False

    def shutdown(self) -> None:
        """Release pygame mixer resources. Thread-safe."""
        # No task may still be using Sound objects when the process-wide mixer
        # is released. Modules stop their producers before Shell calls this.
        shutdown_audio_pool(wait=True, timeout=5.0)
        with self._lock:
            if not self._initialized:
                return
            safe_call(self._pygame.mixer.quit)
            self._initialized = False

    @property
    def is_initialized(self) -> bool:
        with self._lock:
            return self._initialized and bool(
                self._pygame and safe_call(self._pygame.mixer.get_init)
            )

    # ── sound generation ───────────────────────────────────────────

    def generate_beep(
        self,
        frequency: float = 1000,
        duration: float = 0.5,
        volume: float = 0.5,
        sample_rate: int = 22050,
    ) -> Optional[object]:
        """Generate a short beep Sound object. Returns None on failure."""
        if not self._initialized:
            return None

        try:
            samples = int(sample_rate * duration)
            buf = np.zeros((samples,), dtype=np.int16)

            for i in range(samples):
                sample = (
                    volume * 32767 * math.sin(2 * math.pi * frequency * i / sample_rate)
                )
                fade_len = int(sample_rate * 0.05)
                if i < fade_len:
                    envelope = i / fade_len
                elif i > samples - fade_len:
                    envelope = (samples - i) / fade_len
                else:
                    envelope = 1.0
                buf[i] = int(sample * envelope)

            return self._pygame.mixer.Sound(buffer=buf)
        except Exception:
            logger.exception("Failed to generate beep")
            return None

    # ── playback ───────────────────────────────────────────────────

    def play_beep(
        self,
        frequency: float = 800,
        duration: float = 0.3,
        volume: float = 0.4,
    ) -> bool:
        """Play one generated tone, falling back to the system sound."""
        if not self.is_initialized and not self.initialize():
            return self.play_fallback()
        sound = self.generate_beep(frequency, duration, volume)
        if sound is None:
            return self.play_fallback()
        try:
            sound.play()
            return True
        except Exception:
            logger.exception("Failed to play beep")
            return self.play_fallback()

    def play_beep_async(
        self,
        task_name: str = "beep",
        frequency: float = 800,
        duration: float = 0.3,
        volume: float = 0.4,
    ) -> None:
        """Submit a bounded fire-and-forget beep to the shared audio pool."""
        def task() -> bool:
            return self.play_beep(frequency, duration, volume)

        _get_audio_pool().submit(task_name, task)

    def play_alert(self) -> bool:
        """Play a short two-tone alert (success / failure)."""
        if not self.is_initialized:
            self.initialize()
            if not self.is_initialized:
                return self.play_fallback()

        s1 = self.generate_beep(frequency=1000, duration=0.2, volume=0.3)
        s2 = self.generate_beep(frequency=1200, duration=0.2, volume=0.3)
        if s1 and s2:
            s1.play()
            self._pygame.time.wait(200)
            s2.play()
            self._pygame.time.wait(200)
            return True
        return self.play_fallback()

    def play_continuous(self, duration: float, stop_check=None) -> bool:
        """Play a repeating alert for `duration` seconds.

        Args:
            duration: How long to keep playing (seconds).
            stop_check: Optional callable that returns True to abort early.
        """
        if not self.is_initialized:
            self.initialize()
            if not self.is_initialized:
                return self.play_fallback()

        s1 = self.generate_beep(frequency=1500, duration=0.1, volume=0.2)
        s2 = self.generate_beep(frequency=1600, duration=0.1, volume=0.2)
        if not (s1 and s2):
            return self.play_fallback()

        end = time.time() + duration
        while time.time() < end:
            if stop_check and stop_check():
                break
            s1.play()
            self._pygame.time.wait(100)
            if time.time() >= end:
                break
            s2.play()
            self._pygame.time.wait(100)
        return True

    def play_fallback(self) -> bool:
        """Windows-only beep fallback."""
        try:
            import winsound
            winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS)
            return True
        except Exception:
            return False
