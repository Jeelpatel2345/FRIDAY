
from unittest.mock import Mock

import pytest

from app.automation.models import ActionRequest, ActionResult
from app.voice.assistant_service import VoiceAssistantService


@pytest.fixture
def dependencies():
    speech_to_text = Mock()
    speech_synthesis = Mock()
    assistant = Mock()
    command_router = Mock()
    command_executor = Mock()

    service = VoiceAssistantService(
        speech_to_text=speech_to_text,
        speech_synthesis=speech_synthesis,
        assistant=assistant,
        command_router=command_router,
        command_executor=command_executor,
    )

    return {
        "service": service,
        "speech_to_text": speech_to_text,
        "speech_synthesis": speech_synthesis,
        "assistant": assistant,
        "command_router": command_router,
        "command_executor": command_executor,
    }


def test_conversation_uses_ai_and_speaks_response(dependencies):
    deps = dependencies
    deps["speech_to_text"].listen.return_value = "Hello Friday"
    deps["command_router"].route.return_value = None
    deps["assistant"].respond.return_value = "Hello! How can I help?"

    result = deps["service"].listen_and_respond()

    assert result.recognized_text == "Hello Friday"
    assert result.response_text == "Hello! How can I help?"
    assert result.interaction_type == "conversation"
    assert result.action_result is None

    deps["assistant"].respond.assert_called_once_with("Hello Friday")
    deps["speech_synthesis"].speak.assert_called_once_with(
        "Hello! How can I help?"
    )
    deps["command_executor"].execute.assert_not_called()


def test_automation_executes_command_and_speaks_friendly_response(dependencies):
    deps = dependencies
    request = ActionRequest(
        action="website.open",
        parameters={"url": "https://www.youtube.com"},
    )
    action_result = ActionResult(
        success=True,
        message="https://www.youtube.com opened successfully.",
    )

    deps["speech_to_text"].listen.return_value = "Open YouTube"
    deps["command_router"].route.return_value = request
    deps["command_executor"].execute.return_value = action_result

    result = deps["service"].listen_and_respond()

    assert result.recognized_text == "Open YouTube"
    assert result.response_text == "Opening YouTube."
    assert result.interaction_type == "automation"
    assert result.action_result == action_result

    deps["command_executor"].execute.assert_called_once_with(request)
    deps["speech_synthesis"].speak.assert_called_once_with(
        "Opening YouTube."
    )
    deps["assistant"].respond.assert_not_called()


def test_application_automation_speaks_friendly_response(dependencies):
    deps = dependencies
    request = ActionRequest(
        action="application.open",
        parameters={"app_id": "calculator"},
    )
    action_result = ActionResult(
        success=True,
        message="Application launched successfully.",
    )

    deps["speech_to_text"].listen.return_value = "Open Calculator"
    deps["command_router"].route.return_value = request
    deps["command_executor"].execute.return_value = action_result

    result = deps["service"].listen_and_respond()

    assert result.response_text == "Opening Calculator."
    assert result.interaction_type == "automation"
    assert result.action_result.success is True

    deps["speech_synthesis"].speak.assert_called_once_with(
        "Opening Calculator."
    )
    deps["assistant"].respond.assert_not_called()


def test_failed_automation_speaks_friendly_error(dependencies):
    deps = dependencies
    request = ActionRequest(
        action="application.open",
        parameters={"app_id": "unknown"},
    )
    action_result = ActionResult(
        success=False,
        message="The requested application could not be opened.",
    )

    deps["speech_to_text"].listen.return_value = "Open unknown app"
    deps["command_router"].route.return_value = request
    deps["command_executor"].execute.return_value = action_result

    result = deps["service"].listen_and_respond()

    assert result.interaction_type == "automation"
    assert result.action_result is not None
    assert result.action_result.success is False
    assert result.response_text == "I couldn't open Unknown."

    deps["speech_synthesis"].speak.assert_called_once_with(
        "I couldn't open Unknown."
    )
    deps["assistant"].respond.assert_not_called()


def test_unknown_website_uses_readable_website_name(dependencies):
    deps = dependencies
    request = ActionRequest(
        action="website.open",
        parameters={"url": "https://www.github.com"},
    )
    action_result = ActionResult(
        success=True,
        message="Website opened successfully.",
    )

    deps["speech_to_text"].listen.return_value = "Open GitHub"
    deps["command_router"].route.return_value = request
    deps["command_executor"].execute.return_value = action_result

    result = deps["service"].listen_and_respond()

    assert result.response_text == "Opening Github."
    deps["speech_synthesis"].speak.assert_called_once_with(
        "Opening Github."
    )


def test_empty_recognition_does_not_call_ai_or_speak(dependencies):
    deps = dependencies
    deps["speech_to_text"].listen.return_value = "   "

    result = deps["service"].listen_and_respond()

    assert result.recognized_text == ""
    assert result.response_text == ""
    assert result.interaction_type == "conversation"
    assert result.action_result is None

    deps["command_router"].route.assert_not_called()
    deps["command_executor"].execute.assert_not_called()
    deps["assistant"].respond.assert_not_called()
    deps["speech_synthesis"].speak.assert_not_called()


def test_recognized_text_is_trimmed_before_processing(dependencies):
    deps = dependencies
    deps["speech_to_text"].listen.return_value = "  Hello Friday  "
    deps["command_router"].route.return_value = None
    deps["assistant"].respond.return_value = "Hello!"

    result = deps["service"].listen_and_respond()

    assert result.recognized_text == "Hello Friday"
    deps["assistant"].respond.assert_called_once_with("Hello Friday")


@pytest.mark.parametrize(
    "duration",
    [0, -1, -0.5, True, "5", None],
)
def test_invalid_duration_is_rejected(dependencies, duration):
    with pytest.raises(ValueError):
        dependencies["service"].listen_and_respond(
            duration_seconds=duration
        )

    dependencies["speech_to_text"].listen.assert_not_called()


def test_custom_duration_is_passed_to_speech_to_text(dependencies):
    deps = dependencies
    deps["speech_to_text"].listen.return_value = ""

    deps["service"].listen_and_respond(duration_seconds=3.5)

    deps["speech_to_text"].listen.assert_called_once_with(
        duration_seconds=3.5
    )
    

from types import SimpleNamespace
import threading


def test_service_properties_return_injected_dependencies(dependencies):
    service = dependencies["service"]

    assert service.speech_to_text is dependencies["speech_to_text"]
    assert service.speech_synthesis is dependencies["speech_synthesis"]


def test_list_voices_returns_provider_voices(dependencies):
    voices = [Mock(name="voice_1"), Mock(name="voice_2")]
    dependencies["speech_synthesis"].list_voices.return_value = voices

    assert dependencies["service"].list_voices() == voices


def test_list_voices_returns_empty_when_provider_has_no_method(dependencies):
    service = VoiceAssistantService(
        speech_to_text=Mock(),
        speech_synthesis=SimpleNamespace(),
        assistant=Mock(),
        command_router=Mock(),
        command_executor=Mock(),
    )

    assert service.list_voices() == []


def test_configure_synthesis_passes_all_settings(dependencies):
    service = dependencies["service"]

    service.configure_synthesis(
        rate=180,
        volume=0.7,
        voice_id="voice-1",
        language="en-US",
    )

    dependencies["speech_synthesis"].configure.assert_called_once_with(
        rate=180,
        volume=0.7,
        voice_id="voice-1",
        language="en-US",
    )


def test_configure_synthesis_handles_missing_provider_method():
    service = VoiceAssistantService(
        speech_to_text=Mock(),
        speech_synthesis=SimpleNamespace(),
        assistant=Mock(),
        command_router=Mock(),
        command_executor=Mock(),
    )

    service.configure_synthesis(rate=150)


def test_speak_text_passes_callbacks_and_stop_event(dependencies):
    service = dependencies["service"]
    callback = Mock()
    stop_event = threading.Event()

    service.speak_text(
        "Hello Friday",
        word_callback=callback,
        stop_event=stop_event,
    )

    dependencies["speech_synthesis"].speak.assert_called_once_with(
        "Hello Friday",
        word_callback=callback,
        stop_event=stop_event,
    )


def test_speak_text_falls_back_for_legacy_provider(dependencies):
    synthesis = dependencies["speech_synthesis"]
    synthesis.speak.side_effect = [TypeError("Unsupported arguments"), None]

    dependencies["service"].speak_text("Hello Friday")

    assert synthesis.speak.call_count == 2
    synthesis.speak.assert_called_with("Hello Friday")


def test_listen_once_uses_smart_listener(dependencies):
    deps = dependencies
    deps["speech_to_text"].listen_smart.return_value = "  Hello Friday  "

    stop_event = threading.Event()
    level_callback = Mock()
    speech_started_callback = Mock()

    result = deps["service"].listen_once(
        max_duration_seconds=12.0,
        silence_duration_seconds=1.5,
        initial_wait_seconds=4.0,
        silence_threshold=0.02,
        stop_event=stop_event,
        level_callback=level_callback,
        speech_started_callback=speech_started_callback,
    )

    assert result == "Hello Friday"

    deps["speech_to_text"].listen_smart.assert_called_once_with(
        max_duration_seconds=12.0,
        silence_duration_seconds=1.5,
        initial_wait_seconds=4.0,
        silence_threshold=0.02,
        stop_event=stop_event,
        level_callback=level_callback,
        speech_started_callback=speech_started_callback,
    )

    deps["speech_to_text"].listen.assert_not_called()


def test_listen_once_uses_legacy_listener_when_smart_missing():
    stt = SimpleNamespace(listen=Mock(return_value="  Hello  "))

    service = VoiceAssistantService(
        speech_to_text=stt,
        speech_synthesis=Mock(),
        assistant=Mock(),
        command_router=Mock(),
        command_executor=Mock(),
    )

    assert service.listen_once(max_duration_seconds=10.0) == "Hello"
    stt.listen.assert_called_once_with(duration_seconds=5.0)


def test_listen_once_uses_shorter_requested_duration():
    stt = SimpleNamespace(listen=Mock(return_value="Hello"))

    service = VoiceAssistantService(
        speech_to_text=stt,
        speech_synthesis=Mock(),
        assistant=Mock(),
        command_router=Mock(),
        command_executor=Mock(),
    )

    service.listen_once(max_duration_seconds=3.0)

    stt.listen.assert_called_once_with(duration_seconds=3.0)


def test_listen_once_rejects_non_string_result(dependencies):
    dependencies["speech_to_text"].listen_smart.return_value = None

    with pytest.raises(TypeError, match="Speech recognition must return text"):
        dependencies["service"].listen_once()


def test_process_recognized_text_rejects_non_string(dependencies):
    with pytest.raises(TypeError, match="Speech recognition must return text"):
        dependencies["service"].process_recognized_text(None)


def test_process_recognized_text_returns_empty_result(dependencies):
    result = dependencies["service"].process_recognized_text("   ")

    assert result.recognized_text == ""
    assert result.response_text == ""
    assert result.interaction_type == "conversation"
    assert result.action_result is None

    dependencies["command_router"].route.assert_not_called()
    dependencies["assistant"].respond.assert_not_called()


def test_process_recognized_text_uses_ai(dependencies):
    deps = dependencies
    deps["command_router"].route.return_value = None
    deps["assistant"].respond.return_value = "Hello!"

    result = deps["service"].process_recognized_text("  Hello Friday  ")

    assert result.recognized_text == "Hello Friday"
    assert result.response_text == "Hello!"
    assert result.interaction_type == "conversation"

    deps["assistant"].respond.assert_called_once_with("Hello Friday")


def test_process_recognized_text_passes_custom_system_prompt(dependencies):
    deps = dependencies
    deps["command_router"].route.return_value = None
    deps["assistant"].respond.return_value = "Ready!"

    result = deps["service"].process_recognized_text(
        "Hello",
        system_prompt="You are a helpful assistant.",
    )

    assert result.response_text == "Ready!"

    deps["assistant"].respond.assert_called_once_with(
        "Hello",
        system_prompt="You are a helpful assistant.",
    )


def test_process_recognized_text_executes_automation(dependencies):
    deps = dependencies

    request = ActionRequest(
        action="application.open",
        parameters={"app_id": "calculator"},
    )
    action_result = ActionResult(
        success=True,
        message="Opened",
    )

    deps["command_router"].route.return_value = request
    deps["command_executor"].execute.return_value = action_result

    result = deps["service"].process_recognized_text("  Open calculator  ")

    assert result.recognized_text == "Open calculator"
    assert result.response_text == "Opening Calculator."
    assert result.interaction_type == "automation"
    assert result.action_result == action_result

    deps["command_executor"].execute.assert_called_once_with(request)
    deps["assistant"].respond.assert_not_called()


def test_process_recognized_text_updates_conversation_history(dependencies):
    deps = dependencies

    request = ActionRequest(
        action="application.open",
        parameters={"app_id": "calculator"},
    )
    action_result = ActionResult(success=True, message="Opened")

    conversation_manager = Mock()
    deps["assistant"].conversation_manager = conversation_manager
    deps["command_router"].route.return_value = request
    deps["command_executor"].execute.return_value = action_result

    deps["service"].process_recognized_text("Open calculator")

    conversation_manager.add_user_message.assert_called_once_with(
        "Open calculator"
    )
    conversation_manager.add_assistant_message.assert_called_once_with(
        "Opening Calculator."
    )


def test_process_recognized_text_handles_history_failure(dependencies):
    deps = dependencies

    request = ActionRequest(
        action="application.open",
        parameters={"app_id": "calculator"},
    )
    action_result = ActionResult(success=True, message="Opened")

    conversation_manager = Mock()
    conversation_manager.add_user_message.side_effect = RuntimeError("History error")

    deps["assistant"].conversation_manager = conversation_manager
    deps["command_router"].route.return_value = request
    deps["command_executor"].execute.return_value = action_result

    result = deps["service"].process_recognized_text("Open calculator")

    assert result.response_text == "Opening Calculator."
    assert result.interaction_type == "automation"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.google.com/search?q=python", "Google search for python"),
        ("https://www.youtube.com/results?search_query=music", "YouTube search for music"),
        ("https://www.google.com", "Google"),
        ("https://www.youtube.com", "YouTube"),
        ("https://web.whatsapp.com", "WhatsApp"),
        ("https://open.spotify.com", "Spotify"),
        ("https://www.github.com", "Github"),
        ("https://www.my-test-site.com", "My Test Site"),
    ],
)
def test_website_target_resolution(url, expected):
    request = ActionRequest(
        action="website.open",
        parameters={"url": url},
    )

    assert VoiceAssistantService._get_action_target(request) == expected


def test_google_search_with_empty_query_uses_google_name():
    request = ActionRequest(
        action="website.open",
        parameters={"url": "https://www.google.com/search?q=%20"},
    )

    assert VoiceAssistantService._get_action_target(request) == "Google"


def test_youtube_search_with_empty_query_uses_youtube_name():
    request = ActionRequest(
        action="website.open",
        parameters={"url": "https://www.youtube.com/results?search_query=%20"},
    )

    assert VoiceAssistantService._get_action_target(request) == "YouTube"


@pytest.mark.parametrize(
    ("action", "parameters"),
    [
        ("application.open", {"app_id": "visual_studio_code"}),
        ("application.open", {"app_id": "my-editor"}),
        ("application.open", {"app_id": "  "}),
        ("website.open", {"url": 123}),
        ("unknown.action", {}),
        ("website.open", {}),
    ],
)
def test_action_target_fallbacks(action, parameters):
    request = ActionRequest(
        action=action,
        parameters=parameters,
    )

    result = VoiceAssistantService._get_action_target(request)

    if action == "application.open" and parameters.get("app_id") == "visual_studio_code":
        assert result == "Visual Studio Code"
    elif action == "application.open" and parameters.get("app_id") == "my-editor":
        assert result == "My Editor"
    else:
        assert result == "the requested item"

    
def test_stop_stops_speech_synthesis(dependencies):
    deps = dependencies

    deps["service"].stop()

    deps["speech_synthesis"].stop.assert_called_once_with()



def test_non_string_recognition_result_is_rejected(dependencies):
    deps = dependencies
    deps["speech_to_text"].listen.return_value = None

    with pytest.raises(TypeError, match="Speech recognition must return text"):
        deps["service"].listen_and_respond()

    deps["command_router"].route.assert_not_called()
    deps["assistant"].respond.assert_not_called()
