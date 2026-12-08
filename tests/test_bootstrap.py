
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.bootstrap import FridayApplication


def test_application_startup():
    application = FridayApplication()

    status = application.start()

    assert status["name"] == "FRIDAY"
    assert status["health"]["status"] == "healthy"
    assert application.assistant.is_running is True

    application.shutdown()


def test_application_shutdown():
    application = FridayApplication()

    application.start()
    application.shutdown()

    assert application.assistant.is_running is False


def test_ai_provider_is_registered_when_available(monkeypatch):
    from app import bootstrap

    fake_provider = object()

    monkeypatch.setattr(
        bootstrap,
        "initialize_ai_provider",
        lambda config: fake_provider,
    )

    application = FridayApplication()

    assert application.ai_provider is fake_provider
    assert application.services.has("ai_provider")
    assert application.services.get("ai_provider") is fake_provider


def test_ai_provider_is_optional(monkeypatch):
    from app import bootstrap

    monkeypatch.setattr(
        bootstrap,
        "initialize_ai_provider",
        lambda config: None,
    )

    application = FridayApplication()

    assert application.ai_provider is None
    assert not application.services.has("ai_provider")


def test_duplicate_application_startup():
    application = FridayApplication()

    application.start()

    try:
        with pytest.raises(RuntimeError):
            application.start()
    finally:
        application.shutdown()


def test_application_services():
    application = FridayApplication()

    assert application.services.has("assistant")
    assert application.services.has("event_bus")
    assert application.services.has("health_monitor")
    assert application.services.has("database")
    assert application.services.has("settings_store")

    assert application.services.has("application_registry")
    assert application.services.has("application_catalog")

    assert (
        application.services.get("application_catalog")
        is application.application_catalog
    )

    assert (
        application.services.get("application_registry")
        is application.application_registry
    )


def test_application_catalog_resolves_registered_application():
    application = FridayApplication()

    catalog = application.services.get("application_catalog")

    result = catalog.resolve("Spotify")

    assert result is not None
    assert result.display_name == "Spotify"
    assert result.app_id == "spotify"


def test_application_catalog_exposes_discovered_applications():
    application = FridayApplication()

    catalog = application.services.get("application_catalog")

    applications = catalog.list_applications()

    assert isinstance(applications, tuple)

def test_voice_assistant_is_disabled_by_default(monkeypatch):
    from app import bootstrap

    monkeypatch.setattr(
        bootstrap.settings,
        "VOICE_ENABLED",
        False,
    )

    configured_voice_factory = Mock()

    monkeypatch.setattr(
        bootstrap,
        "create_configured_voice_providers",
        configured_voice_factory,
    )

    application = FridayApplication()

    assert application.voice_assistant is None
    assert not application.services.has("voice_assistant")

    configured_voice_factory.assert_not_called()


def test_voice_assistant_is_stopped_during_application_shutdown():
    application = FridayApplication()
    voice_assistant = Mock()

    application.voice_assistant = voice_assistant

    application.start()
    application.shutdown()

    voice_assistant.stop.assert_called_once_with()
    assert application.assistant.is_running is False



def test_voice_shutdown_failure_does_not_interrupt_application_cleanup():
    application = FridayApplication()
    voice_assistant = Mock()

    voice_assistant.stop.side_effect = RuntimeError(
        "Voice shutdown failed"
    )

    application.voice_assistant = voice_assistant

    application.start()
    application.shutdown()

    voice_assistant.stop.assert_called_once_with()

    assert application.assistant.is_running is False
    assert application.lifecycle.state == "stopped"


def test_application_catalog_refreshes_during_startup():
    application = FridayApplication()

    refresh_mock = Mock(return_value=0)
    application.application_catalog.refresh_if_stale = refresh_mock

    try:
        application.start()

        refresh_mock.assert_called_once_with()
    finally:
        application.shutdown()


def test_application_catalog_refreshes_after_restart():
    application = FridayApplication()

    refresh_mock = Mock(return_value=0)
    application.application_catalog.refresh_if_stale = refresh_mock

    try:
        first_status = application.start()

        assert first_status["health"]["status"] == "healthy"
        refresh_mock.assert_called_once_with()

        second_status = application.restart()

        assert second_status["health"]["status"] == "healthy"
        assert application.assistant.is_running is True
        assert application.lifecycle.state == "running"
        assert application.database.health_check() is True
        assert refresh_mock.call_count == 2
    finally:
        application.shutdown()


def test_application_catalog_remains_accessible_after_restart():
    application = FridayApplication()

    try:
        application.start()
        application.restart()

        catalog = application.services.get("application_catalog")

        assert catalog is application.application_catalog
        assert catalog.resolve("Spotify") is not None
    finally:
        application.shutdown()


def test_voice_assistant_is_registered_when_enabled(monkeypatch):
    from app import bootstrap

    monkeypatch.setattr(
        bootstrap.settings,
        "VOICE_ENABLED",
        True,
    )

    recognition_provider = object()
    synthesis_provider = object()
    audio_capture = object()
    speech_to_text = object()
    application_registry = object()
    command_router = object()
    command_executor = object()
    voice_assistant = object()

    configured_voice = SimpleNamespace(
        create_recognition_provider=Mock(
            return_value=recognition_provider
        ),
        create_synthesis_provider=Mock(
            return_value=synthesis_provider
        ),
    )

    monkeypatch.setattr(
        bootstrap,
        "create_configured_voice_providers",
        Mock(return_value=configured_voice),
    )

    audio_capture_factory = Mock(return_value=audio_capture)
    monkeypatch.setattr(
        bootstrap,
        "AudioCapture",
        audio_capture_factory,
    )

    speech_to_text_factory = Mock(return_value=speech_to_text)
    monkeypatch.setattr(
        bootstrap,
        "SpeechToTextService",
        speech_to_text_factory,
    )

    monkeypatch.setattr(
        bootstrap,
        "create_default_application_registry",
        Mock(return_value=application_registry),
    )

    router_factory = Mock(return_value=command_router)
    monkeypatch.setattr(
        bootstrap,
        "NaturalLanguageCommandRouter",
        router_factory,
    )

    executor_factory = Mock(return_value=command_executor)
    monkeypatch.setattr(
        bootstrap,
        "create_command_executor",
        executor_factory,
    )

    voice_assistant_factory = Mock(return_value=voice_assistant)
    monkeypatch.setattr(
        bootstrap,
        "VoiceAssistantService",
        voice_assistant_factory,
    )

    application = FridayApplication()

    assert application.voice_assistant is voice_assistant
    assert application.services.has("voice_assistant")
    assert (
        application.services.get("voice_assistant")
        is voice_assistant
    )

    configured_voice.create_recognition_provider.assert_called_once()
    configured_voice.create_synthesis_provider.assert_called_once()

    audio_capture_factory.assert_called_once_with(
        sample_rate=bootstrap.settings.VOICE_SAMPLE_RATE,
        channels=1,
    )

    speech_to_text_factory.assert_called_once_with(
        audio_capture=audio_capture,
        recognition_provider=recognition_provider,
    )

    router_factory.assert_called_once_with(application_registry)

    executor_factory.assert_called_once()

    executor_call_kwargs = executor_factory.call_args.kwargs

    assert (
        executor_call_kwargs["application_registry"]
        is application_registry
    )
    assert executor_call_kwargs["application_resolver"] is not None
    assert executor_call_kwargs["website_launcher"] is not None

    voice_assistant_factory.assert_called_once_with(
        speech_to_text=speech_to_text,
        speech_synthesis=synthesis_provider,
        assistant=application.assistant,
        command_router=command_router,
        command_executor=command_executor,
    )

    # Main assistant must use the shared automation instances.
    assert application.assistant.command_router is command_router
    assert application.assistant.command_executor is command_executor

    # Shared automation services must be registered correctly.
    assert (
        application.services.get("command_router")
        is command_router
    )
    assert (
        application.services.get("command_executor")
        is command_executor
    )

    # Voice and chat must share the same assistant.
    voice_assistant_factory.assert_called_once_with(
        speech_to_text=speech_to_text,
        speech_synthesis=synthesis_provider,
        assistant=application.assistant,
        command_router=command_router,
        command_executor=command_executor,
    )