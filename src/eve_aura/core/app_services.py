"""Composition container for process-wide EVE-Aura services."""

from __future__ import annotations

from dataclasses import dataclass

from eve_aura.core.events import EventBus
from eve_aura.services import AudioService, ConfigManager, LogService, ScreenCapture
from eve_aura.services.concurrency import ProcessPool


@dataclass(frozen=True)
class AppServices:
    """Explicitly groups the shared services owned by the application."""

    event_bus: EventBus
    log_service: LogService
    config_manager: ConfigManager
    audio_service: AudioService
    screen_capture: ScreenCapture
    process_pool: ProcessPool

    @classmethod
    def create(cls, cache_dir: str) -> "AppServices":
        """Build the default process-wide service set."""
        return cls(
            event_bus=EventBus(),
            log_service=LogService(),
            config_manager=ConfigManager(cache_dir),
            audio_service=AudioService(),
            screen_capture=ScreenCapture(),
            process_pool=ProcessPool(),
        )
