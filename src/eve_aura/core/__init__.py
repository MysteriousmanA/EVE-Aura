"""Core framework — shell, events, registry, and module base class."""

from .events import EventBus, Events
from .app_services import AppServices
from .module_base import BaseModule, ModuleManifest
from .module_host import ModuleHost
from .registry import ModuleRegistry
from .shell import ApplicationShell

__all__ = [
    "ApplicationShell",
    "AppServices",
    "BaseModule",
    "EventBus",
    "Events",
    "ModuleManifest",
    "ModuleHost",
    "ModuleRegistry",
]
