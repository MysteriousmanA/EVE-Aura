"""Event bus for decoupled inter-module communication.

Modules publish events; the shell (and any future subscriber) is notified
synchronously. No direct imports between modules needed.

Usage:
    bus = EventBus()
    bus.publish("module:activated", module_id="local_alert")

Handlers receive (**kwargs) and should NOT throw — exceptions are
caught and logged.
"""

from __future__ import annotations

import logging
import threading
from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional

log = logging.getLogger("eve_aura.events")


# ── Standard event topics ──────────────────────────────────────────
class Events:
    """Well-known event topics. Use these constants instead of raw strings."""

    # Application lifecycle
    APP_STARTING = "app:starting"
    APP_READY = "app:ready"
    APP_CLOSING = "app:closing"

    # Module lifecycle
    MODULE_ACTIVATED = "module:activated"
    MODULE_DEACTIVATED = "module:deactivated"

    # Shared application settings
    SETTINGS_CHANGED = "settings:changed"

    # Local alert: music (and similar) should yield while the alert sounds.
    # kwargs: duration (float, seconds); may be omitted when unknown.
    LOCAL_ALERT_TRIGGERED = "local_alert:triggered"


Handler = Callable[..., None]


class EventSubscription:
    """Idempotent ownership handle returned by :meth:`EventBus.subscribe`."""

    def __init__(self, bus: "EventBus", topic: str, handler: Handler) -> None:
        self._bus: Optional[EventBus] = bus
        self._topic = topic
        self._handler: Optional[Handler] = handler
        self._lock = threading.Lock()

    def dispose(self) -> bool:
        """Unsubscribe once and release references held by this handle."""
        with self._lock:
            bus = self._bus
            handler = self._handler
            if bus is None or handler is None:
                return False
            self._bus = None
            self._handler = None
        bus._release_subscription(self._topic, handler)
        return True


class EventBus:
    """Thread-safe publish-subscribe event bus.

    Handlers are copied under the lock and invoked without it, so they may
    safely subscribe, unsubscribe, or publish another event.
    """

    def __init__(self):
        self._subscribers: Dict[str, List[Handler]] = defaultdict(list)
        # Keep registrations in lists rather than dictionaries because any
        # callable is a valid handler, including callable objects that are not
        # hashable.
        self._subscription_counts: Dict[str, List[tuple[Handler, int]]] = defaultdict(list)
        self._lock = threading.Lock()

    def subscribe(self, topic: str, handler: Handler) -> EventSubscription:
        """Register a handler and return an idempotent ownership handle."""
        with self._lock:
            if handler not in self._subscribers[topic]:
                self._subscribers[topic].append(handler)
            registrations = self._subscription_counts[topic]
            for index, (registered, count) in enumerate(registrations):
                if registered == handler:
                    registrations[index] = (registered, count + 1)
                    break
            else:
                registrations.append((handler, 1))
        return EventSubscription(self, topic, handler)

    def unsubscribe(self, topic: str, handler: Handler) -> None:
        """Immediately remove all registrations for a handler."""
        with self._lock:
            try:
                self._subscribers[topic].remove(handler)
            except ValueError:
                pass
            registrations = self._subscription_counts.get(topic)
            if registrations is not None:
                registrations[:] = [
                    item for item in registrations if item[0] != handler
                ]
                if not registrations:
                    self._subscription_counts.pop(topic, None)
            if not self._subscribers.get(topic):
                self._subscribers.pop(topic, None)

    def _release_subscription(self, topic: str, handler: Handler) -> None:
        """Release one owned registration, removing the handler at zero."""
        with self._lock:
            registrations = self._subscription_counts.get(topic)
            if registrations is None:
                return
            for index, (registered, count) in enumerate(registrations):
                if registered != handler:
                    continue
                if count > 1:
                    registrations[index] = (registered, count - 1)
                    return
                registrations.pop(index)
                if not registrations:
                    self._subscription_counts.pop(topic, None)
                break
            else:
                return
            try:
                self._subscribers[topic].remove(handler)
            except ValueError:
                pass
            if not self._subscribers.get(topic):
                self._subscribers.pop(topic, None)

    def publish(self, topic: str, **kwargs: Any) -> None:
        """Fire an event. All matching handlers are called synchronously.

        Handlers MUST NOT block for long periods — offload heavy work
        to a thread if needed. Exceptions in handlers are caught and
        logged, never propagated.
        """
        with self._lock:
            handlers = list(self._subscribers.get(topic, []))

        for handler in handlers:
            try:
                handler(**kwargs)
            except Exception:
                log.exception(
                    "EventBus handler %s crashed on topic %s",
                    getattr(handler, "__name__", handler),
                    topic,
                )
