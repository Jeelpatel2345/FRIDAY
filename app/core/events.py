
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from app.utils.logger import logger


EventHandler = Callable[[dict[str, Any]], None]


class EventBus:
    """Central event communication system for FRIDAY."""

    def __init__(self):
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_name: str, handler: EventHandler) -> None:
        if not event_name.strip():
            raise ValueError("Event name cannot be empty.")

        if handler not in self._subscribers[event_name]:
            self._subscribers[event_name].append(handler)

        logger.debug("Subscribed to event: %s", event_name)

    def unsubscribe(self, event_name: str, handler: EventHandler) -> None:
        handlers = self._subscribers.get(event_name, [])

        if handler in handlers:
            handlers.remove(handler)

        if not handlers:
            self._subscribers.pop(event_name, None)

    def publish(
        self,
        event_name: str,
        payload: dict[str, Any] | None = None
    ) -> int:
        if not event_name.strip():
            raise ValueError("Event name cannot be empty.")

        event_payload = payload or {}

        handlers = list(self._subscribers.get(event_name, []))

        for handler in handlers:
            handler(event_payload)

        logger.debug("Published event: %s", event_name)

        return len(handlers)

    def clear(self) -> None:
        self._subscribers.clear()
