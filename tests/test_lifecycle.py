
import pytest

from app.core.events import EventBus
from app.core.lifecycle import ApplicationLifecycle


from app.bootstrap import FridayApplication


def test_application_restart():

    application = FridayApplication()

    try:
        first_status = application.start()

        assert first_status["health"]["status"] == "healthy"

        application.shutdown()

        second_status = application.start()

        assert second_status["health"]["status"] == "healthy"
        assert application.assistant.is_running is True
        assert application.lifecycle.state == ApplicationLifecycle.RUNNING

    finally:
        application.shutdown()


def test_application_duplicate_shutdown():

    application = FridayApplication()

    application.start()

    application.shutdown()
    application.shutdown()

    assert application.lifecycle.state == ApplicationLifecycle.STOPPED


def test_application_recovers_from_startup_failure(monkeypatch):

    application = FridayApplication()

    def failing_initialize():
        raise RuntimeError("Simulated database startup failure")

    monkeypatch.setattr(
        application.database,
        "initialize",
        failing_initialize
    )

    with pytest.raises(RuntimeError):
        application.start()

    assert application.assistant.is_running is False
    assert application.lifecycle.state == ApplicationLifecycle.STOPPED
    assert application._started is False

def test_initial_lifecycle_state():

    lifecycle = ApplicationLifecycle(EventBus())

    assert lifecycle.state == lifecycle.STOPPED


def test_lifecycle_startup():

    lifecycle = ApplicationLifecycle(EventBus())

    lifecycle.startup()

    assert lifecycle.state == lifecycle.STARTING


def test_lifecycle_ready():

    lifecycle = ApplicationLifecycle(EventBus())

    lifecycle.startup()
    lifecycle.mark_ready()

    assert lifecycle.state == lifecycle.RUNNING


def test_lifecycle_shutdown():

    lifecycle = ApplicationLifecycle(EventBus())

    lifecycle.startup()
    lifecycle.mark_ready()
    lifecycle.shutdown()

    assert lifecycle.state == lifecycle.STOPPED


def test_duplicate_lifecycle_startup():

    lifecycle = ApplicationLifecycle(EventBus())

    lifecycle.startup()

    with pytest.raises(RuntimeError):
        lifecycle.startup()


def test_ready_without_startup():

    lifecycle = ApplicationLifecycle(EventBus())

    with pytest.raises(RuntimeError):
        lifecycle.mark_ready()


def test_startup_event_failure():

    lifecycle = ApplicationLifecycle(EventBus())

    def failing_handler(payload):
        raise RuntimeError("Test event failure")

    lifecycle.event_bus.subscribe(
        "application.starting",
        failing_handler
    )

    with pytest.raises(RuntimeError):
        lifecycle.startup()

    assert lifecycle.state == lifecycle.FAILED

    lifecycle.shutdown()

    assert lifecycle.state == lifecycle.STOPPED


def test_duplicate_shutdown():

    lifecycle = ApplicationLifecycle(EventBus())

    lifecycle.startup()
    lifecycle.shutdown()
    lifecycle.shutdown()

    assert lifecycle.state == lifecycle.STOPPED
