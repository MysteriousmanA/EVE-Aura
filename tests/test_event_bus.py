from __future__ import annotations

import unittest
from unittest import mock

from eve_aura.core.events import EventBus


class EventBusTests(unittest.TestCase):
    def test_subscription_dispose_is_idempotent(self) -> None:
        bus = EventBus()
        received = []
        subscription = bus.subscribe("topic", lambda value: received.append(value))

        bus.publish("topic", value=1)
        self.assertTrue(subscription.dispose())
        self.assertFalse(subscription.dispose())
        bus.publish("topic", value=2)

        self.assertEqual(received, [1])
        self.assertNotIn("topic", bus._subscribers)

    def test_failing_handler_does_not_block_later_handler(self) -> None:
        bus = EventBus()
        received = []

        def fail(**_kwargs) -> None:
            raise RuntimeError("handler failed")

        bus.subscribe("topic", fail)
        bus.subscribe("topic", lambda **_kwargs: received.append("healthy"))

        with mock.patch("eve_aura.core.events.log.exception") as log_exception:
            bus.publish("topic")

        self.assertEqual(received, ["healthy"])
        log_exception.assert_called_once()

    def test_duplicate_subscription_stays_active_until_all_handles_dispose(self) -> None:
        bus = EventBus()
        received = []

        def handler() -> None:
            received.append("called")

        first = bus.subscribe("topic", handler)
        second = bus.subscribe("topic", handler)

        first.dispose()
        bus.publish("topic")
        second.dispose()
        bus.publish("topic")

        self.assertEqual(received, ["called"])

    def test_unhashable_callable_can_be_owned(self) -> None:
        class Handler:
            __hash__ = None

            def __init__(self) -> None:
                self.calls = 0

            def __call__(self) -> None:
                self.calls += 1

        bus = EventBus()
        handler = Handler()
        subscription = bus.subscribe("topic", handler)

        bus.publish("topic")
        subscription.dispose()
        bus.publish("topic")

        self.assertEqual(handler.calls, 1)


if __name__ == "__main__":
    unittest.main()
