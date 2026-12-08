
from app.bootstrap import FridayApplication


def test_full_application_integration():

    application = FridayApplication()

    try:
        status = application.start()

        assert status["name"] == "FRIDAY"
        assert status["health"]["status"] == "healthy"

        assert status["health"]["checks"]["assistant"] is True
        assert status["health"]["checks"]["database"] is True

        assert application.assistant.is_running is True
        assert application.database.health_check() is True

    finally:
        application.shutdown()


def test_database_and_settings_integration():

    application = FridayApplication()

    try:
        application.start()

        store = application.settings_store

        store.set("integration_test", "FRIDAY")

        assert store.get("integration_test") == "FRIDAY"

        assert application.database.health_check() is True

        store.delete("integration_test")

    finally:
        application.shutdown()


def test_service_container_integration():

    application = FridayApplication()

    assert application.services.get("assistant") is application.assistant
    assert application.services.get("database") is application.database
    assert application.services.get("settings_store") is application.settings_store
    assert application.services.get("event_bus") is application.event_bus
    assert application.services.get("health_monitor") is application.health_monitor


def test_health_monitor_database_integration():

    application = FridayApplication()

    try:
        application.start()

        health = application.health_monitor.run_checks()

        assert health["status"] == "healthy"
        assert health["checks"]["assistant"] is True
        assert health["checks"]["database"] is True

    finally:
        application.shutdown()
