
import pytest

from app.core.events import EventBus
from app.core.health import HealthMonitor
from app.core.services import ServiceContainer


def test_event_subscription_and_publishing():
    bus = EventBus()
    received = []

    bus.subscribe("test.event", lambda data: received.append(data))

    count = bus.publish("test.event", {"message": "Hello FRIDAY"})

    assert count == 1
    assert received[0]["message"] == "Hello FRIDAY"


def test_event_unsubscribe():
    bus = EventBus()
    received = []

    handler = lambda data: received.append(data)

    bus.subscribe("test.event", handler)
    bus.unsubscribe("test.event", handler)

    count = bus.publish("test.event", {"message": "Test"})

    assert count == 0
    assert received == []


def test_health_monitor_healthy():
    monitor = HealthMonitor()

    monitor.register_check("database", lambda: True)
    monitor.register_check("assistant", lambda: True)

    result = monitor.run_checks()

    assert result["status"] == "healthy"
    assert result["checks"]["database"] is True


def test_health_monitor_unhealthy():
    monitor = HealthMonitor()

    monitor.register_check("database", lambda: True)
    monitor.register_check("ai_provider", lambda: False)

    result = monitor.run_checks()

    assert result["status"] == "unhealthy"


def test_health_monitor_handles_exception():
    monitor = HealthMonitor()

    def failing_check():
        raise RuntimeError("Service unavailable")

    monitor.register_check("test_service", failing_check)

    result = monitor.run_checks()

    assert result["status"] == "unhealthy"
    assert result["checks"]["test_service"] is False


def test_service_registration():
    container = ServiceContainer()
    service = {"name": "FRIDAY"}

    container.register("assistant", service)

    assert container.has("assistant")
    assert container.get("assistant") is service


def test_duplicate_service_registration():
    container = ServiceContainer()

    container.register("assistant", object())

    with pytest.raises(ValueError):
        container.register("assistant", object())


def test_missing_service():
    container = ServiceContainer()

    with pytest.raises(KeyError):
        container.get("unknown")


def test_service_removal():
    container = ServiceContainer()

    container.register("assistant", object())
    container.remove("assistant")

    assert not container.has("assistant")
