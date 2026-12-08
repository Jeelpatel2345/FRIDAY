
import pytest

from app.core.assistant import FridayAssistant
from types import SimpleNamespace

class FakeAIProvider:

    def __init__(self, response="Hello from AI!"):
        self.response = response
        self.last_prompt = None
        self.last_system_prompt = None

    def generate_response(self, prompt, system_prompt=None):
        self.last_prompt = prompt
        self.last_system_prompt = system_prompt
        return self.response


class FakeCommandRouter:
    def __init__(self, action_request=None):
        self.action_request = action_request
        self.last_message = None

    def route(self, message):
        self.last_message = message
        return self.action_request


class FakeCommandExecutor:
    def __init__(self, result):
        self.result = result
        self.executed_request = None

    def execute(self, request):
        self.executed_request = request
        return self.result


def test_assistant_executes_recognized_automation_command():
    provider = FakeAIProvider()

    action_request = SimpleNamespace(
        action="website.open",
        parameters={"website": "youtube"},
    )

    router = FakeCommandRouter(action_request)

    execution_result = SimpleNamespace(
        success=True,
        message="YouTube opened successfully.",
    )

    executor = FakeCommandExecutor(execution_result)

    assistant = FridayAssistant(
        ai_provider=provider,
        command_router=router,
        command_executor=executor,
    )

    assistant.start()

    response = assistant.respond("Open YouTube")

    assert router.last_message == "Open YouTube"
    assert executor.executed_request is action_request
    assert response == "YouTube opened successfully."
    assert provider.last_prompt is None


def test_assistant_uses_ai_when_no_automation_command_matches():
    provider = FakeAIProvider("This is a normal AI response.")

    router = FakeCommandRouter(action_request=None)

    execution_result = SimpleNamespace(
        success=True,
        message="This should not be executed.",
    )

    executor = FakeCommandExecutor(execution_result)

    assistant = FridayAssistant(
        ai_provider=provider,
        command_router=router,
        command_executor=executor,
    )

    assistant.start()

    response = assistant.respond("Explain artificial intelligence")

    assert router.last_message == "Explain artificial intelligence"
    assert executor.executed_request is None
    assert response == "This is a normal AI response."
    assert provider.last_prompt == "Explain artificial intelligence"


def test_assistant_returns_failed_automation_result():
    provider = FakeAIProvider()

    action_request = SimpleNamespace(
        action="application.open",
        parameters={"application": "unknown"},
    )

    router = FakeCommandRouter(action_request)

    execution_result = SimpleNamespace(
        success=False,
        message="Application could not be opened.",
    )

    executor = FakeCommandExecutor(execution_result)

    assistant = FridayAssistant(
        ai_provider=provider,
        command_router=router,
        command_executor=executor,
    )

    assistant.start()

    response = assistant.respond("Open unknown application")

    assert executor.executed_request is action_request
    assert response == "Application could not be opened."
    assert provider.last_prompt is None

def test_assistant_initial_state():
    assistant = FridayAssistant()

    assert assistant.is_running is False


def test_assistant_start():
    assistant = FridayAssistant()

    response = assistant.start()

    assert assistant.is_running is True
    assert "FRIDAY" in response


def test_assistant_stop():
    assistant = FridayAssistant()

    assistant.start()
    assistant.stop()

    assert assistant.is_running is False


def test_assistant_status():
    assistant = FridayAssistant()

    status = assistant.get_status()

    assert status["name"] == "FRIDAY"
    assert status["running"] is False
    assert status["ai_enabled"] is False


def test_assistant_generates_ai_response():
    provider = FakeAIProvider("Hello! How can I help?")
    assistant = FridayAssistant(ai_provider=provider)

    assistant.start()

    response = assistant.respond("Hello FRIDAY")

    assert response == "Hello! How can I help?"
    assert provider.last_prompt == "Hello FRIDAY"


def test_assistant_passes_system_prompt():
    provider = FakeAIProvider()
    assistant = FridayAssistant(ai_provider=provider)

    assistant.start()

    assistant.respond(
        "Hello",
        system_prompt="You are a helpful assistant."
    )

    assert provider.last_system_prompt == "You are a helpful assistant."


def test_assistant_rejects_empty_message():
    provider = FakeAIProvider()
    assistant = FridayAssistant(ai_provider=provider)

    assistant.start()

    with pytest.raises(ValueError, match="Message cannot be empty"):
        assistant.respond("   ")


def test_assistant_requires_running_state():
    provider = FakeAIProvider()
    assistant = FridayAssistant(ai_provider=provider)

    with pytest.raises(RuntimeError, match="must be running"):
        assistant.respond("Hello")


def test_assistant_handles_disabled_ai():
    assistant = FridayAssistant()

    assistant.start()

    with pytest.raises(RuntimeError, match="AI is not configured"):
        assistant.respond("Hello")


def test_assistant_handles_provider_failure():
    class FailingProvider:

        def generate_response(self, prompt, system_prompt=None):
            raise ConnectionError("Private internal error")

    assistant = FridayAssistant(
        ai_provider=FailingProvider()
    )

    assistant.start()

    with pytest.raises(RuntimeError, match="couldn't generate a response"):
        assistant.respond("Hello")
