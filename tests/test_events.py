
import pytest

from app.core.events import EventBus


@pytest.fixture
def event_bus():
    return EventBus()


def test_event_bus_initializes_empty(event_bus):
    assert event_bus._subscribers == {}


def test_subscribe_registers_handler(event_bus):
    received = []

    def handler(payload):
        received.append(payload)

    event_bus.subscribe("test.event", handler)

    assert handler in event_bus._subscribers["test.event"]


def test_subscribe_prevents_duplicate_handlers(event_bus):
    def handler(payload):
        pass

    event_bus.subscribe("test.event", handler)
    event_bus.subscribe("test.event", handler)

    assert len(event_bus._subscribers["test.event"]) == 1


def test_subscribe_allows_multiple_handlers(event_bus):
    def first(payload):
        pass

    def second(payload):
        pass

    event_bus.subscribe("test.event", first)
    event_bus.subscribe("test.event", second)

    assert len(event_bus._subscribers["test.event"]) == 2


def test_subscribe_rejects_empty_event_name(event_bus):
    with pytest.raises(ValueError, match="Event name cannot be empty"):
        event_bus.subscribe("   ", lambda payload: None)


def test_unsubscribe_removes_handler(event_bus):
    def handler(payload):
        pass

    event_bus.subscribe("test.event", handler)
    event_bus.unsubscribe("test.event", handler)

    assert "test.event" not in event_bus._subscribers


def test_unsubscribe_preserves_other_handlers(event_bus):
    def first(payload):
        pass

    def second(payload):
        pass

    event_bus.subscribe("test.event", first)
    event_bus.subscribe("test.event", second)

    event_bus.unsubscribe("test.event", first)

    assert event_bus._subscribers["test.event"] == [second]


def test_unsubscribe_unknown_handler(event_bus):
    def handler(payload):
        pass

    event_bus.subscribe("test.event", handler)
    event_bus.unsubscribe("test.event", lambda payload: None)

    assert event_bus._subscribers["test.event"] == [handler]


def test_unsubscribe_unknown_event(event_bus):
    event_bus.unsubscribe("missing.event", lambda payload: None)

    assert event_bus._subscribers == {}


def test_publish_calls_subscribers(event_bus):
    received = []

    def handler(payload):
        received.append(payload)

    event_bus.subscribe("test.event", handler)

    count = event_bus.publish(
        "test.event",
        {"message": "Hello FRIDAY"},
    )

    assert count == 1
    assert received == [{"message": "Hello FRIDAY"}]


def test_publish_calls_multiple_subscribers(event_bus):
    received = []

    def first(payload):
        received.append(("first", payload))

    def second(payload):
        received.append(("second", payload))

    event_bus.subscribe("test.event", first)
    event_bus.subscribe("test.event", second)

    count = event_bus.publish("test.event", {"value": 10})

    assert count == 2
    assert len(received) == 2


def test_publish_without_payload_uses_empty_dictionary(event_bus):
    received = []

    event_bus.subscribe("test.event", received.append)

    count = event_bus.publish("test.event")

    assert count == 1
    assert received == [{}]


def test_publish_with_empty_payload_uses_empty_dictionary(event_bus):
    received = []

    event_bus.subscribe("test.event", received.append)

    event_bus.publish("test.event", {})

    assert received == [{}]


def test_publish_without_subscribers_returns_zero(event_bus):
    count = event_bus.publish("test.event")

    assert count == 0


def test_publish_rejects_empty_event_name(event_bus):
    with pytest.raises(ValueError, match="Event name cannot be empty"):
        event_bus.publish("   ")


def test_publish_propagates_handler_exception(event_bus):
    def failing_handler(payload):
        raise RuntimeError("Handler failed")

    event_bus.subscribe("test.event", failing_handler)

    with pytest.raises(RuntimeError, match="Handler failed"):
        event_bus.publish("test.event")


def test_clear_removes_all_subscriptions(event_bus):
    event_bus.subscribe("event.one", lambda payload: None)
    event_bus.subscribe("event.two", lambda payload: None)

    event_bus.clear()

    assert event_bus._subscribers == {}


def test_clear_allows_new_subscriptions(event_bus):
    event_bus.subscribe("test.event", lambda payload: None)

    event_bus.clear()

    received = []
    event_bus.subscribe("test.event", received.append)
    event_bus.publish("test.event", {"status": "working"})

    assert received == [{"status": "working"}]


def test_unsubscribe_removes_empty_event_list(event_bus):
    def handler(payload):
        pass

    event_bus.subscribe("test.event", handler)
    event_bus.unsubscribe("test.event", handler)

    assert "test.event" not in event_bus._subscribers
