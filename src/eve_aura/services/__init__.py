"""Shared services layer for EVE-Aura.

Services in this package provide reusable infrastructure that modules depend on.
They are instantiated once by the ApplicationShell and injected into modules.
"""

from .audio import AudioService
from .screen_capture import ScreenCapture
from .config_manager import ConfigManager
from .logging import LogService
from .concurrency import TaskRunner, ManagedThreadPool, ProcessPool

__all__ = [
    "AudioService",
    "ScreenCapture",
    "ConfigManager",
    "LogService",
    "TaskRunner",
    "ManagedThreadPool",
    "ProcessPool",
]
