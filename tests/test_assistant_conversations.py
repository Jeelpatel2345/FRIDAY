
import pytest

from app.core.assistant import FridayAssistant


class FakeAIProvider:
    def __init__(self, response="Hello from FRIDAY"):
        self.response = response
        self.last_prompt = None

    def generate_response(self, prompt, system_prompt=None):
        self.last_prompt = prompt
        return self.response


class FakeConversationManager:
    def __init__(self):
        self.active_conversation_id = None
        self.messages = []

    def start_conversation(self):
        self.active_conversation_id = "test-conversation"
        return None

    def add_user_message(self, content):
        self.messages.append({"role": "user", "content": content})

    def add_assistant_message(self, content):
        self.messages.append({"role": "assistant", "content": content})

    def get_context(self):
        return list(self.messages)


def test_start_creates_conversation():
    manager = FakeConversationManager()
    assistant = FridayAssistant(conversation_manager=manager)

    assistant.start()

    assert manager.active_conversation_id == "test-conversation"


def test_respond_saves_user_and_assistant_messages():
    provider = FakeAIProvider("Hello!")
    manager = FakeConversationManager()
    assistant = FridayAssistant(provider, manager)
    assistant.start()

    result = assistant.respond("Hi FRIDAY")

    assert result == "Hello!"
    assert manager.messages == [
        {"role": "user", "content": "Hi FRIDAY"},
        {"role": "assistant", "content": "Hello!"},
    ]


def test_respond_includes_conversation_context():
    provider = FakeAIProvider()
    manager = FakeConversationManager()
    assistant = FridayAssistant(provider, manager)
    assistant.start()

    assistant.respond("Remember my project is FRIDAY")

    assert "Remember my project is FRIDAY" in provider.last_prompt
    assert "USER:" in provider.last_prompt


def test_multiple_messages_preserve_context():
    provider = FakeAIProvider()
    manager = FakeConversationManager()
    assistant = FridayAssistant(provider, manager)
    assistant.start()

    assistant.respond("My project is FRIDAY")
    assistant.respond("What is my project called?")

    assert "My project is FRIDAY" in provider.last_prompt
    assert "What is my project called?" in provider.last_prompt


def test_assistant_without_conversation_manager_still_works():
    provider = FakeAIProvider("Working!")
    assistant = FridayAssistant(ai_provider=provider)
    assistant.start()

    result = assistant.respond("Hello")

    assert result == "Working!"
    assert provider.last_prompt == "Hello"


def test_status_reports_conversation_enabled():
    manager = FakeConversationManager()
    assistant = FridayAssistant(conversation_manager=manager)

    status = assistant.get_status()

    assert status["conversation_enabled"] is True


def test_invalid_message_is_rejected():
    assistant = FridayAssistant(ai_provider=FakeAIProvider())
    assistant.start()

    with pytest.raises(ValueError):
        assistant.respond("   ")
