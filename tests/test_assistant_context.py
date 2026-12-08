
import pytest

from app.core.assistant import FridayAssistant


class FakeAIProvider:
    def __init__(self, response="Hello Jeel!", should_fail=False):
        self.response = response
        self.should_fail = should_fail
        self.last_prompt = None
        self.last_system_prompt = None

    def generate_response(self, prompt, system_prompt=None):
        self.last_prompt = prompt
        self.last_system_prompt = system_prompt

        if self.should_fail:
            raise RuntimeError("Simulated AI failure")

        return self.response


class FakeConversationManager:
    def __init__(self):
        self.active_conversation_id = "test-conversation"
        self.messages = []

    def start_conversation(self):
        self.active_conversation_id = "test-conversation"

    def add_user_message(self, content):
        self.messages.append({
            "role": "user",
            "content": content,
        })

    def add_assistant_message(self, content):
        self.messages.append({
            "role": "assistant",
            "content": content,
        })

    def get_context(self):
        return list(self.messages)


def create_running_assistant(provider=None, manager=None):
    assistant = FridayAssistant(
        ai_provider=provider or FakeAIProvider(),
        conversation_manager=manager or FakeConversationManager(),
    )

    assistant.start()
    return assistant


def test_assistant_includes_conversation_history():
    provider = FakeAIProvider()
    manager = FakeConversationManager()

    manager.messages.append({
        "role": "user",
        "content": "My name is Jeel.",
    })

    manager.messages.append({
        "role": "assistant",
        "content": "Nice to meet you, Jeel!",
    })

    assistant = create_running_assistant(provider, manager)

    assistant.respond("What is my name?")

    assert "My name is Jeel." in provider.last_prompt
    assert "Nice to meet you, Jeel!" in provider.last_prompt
    assert "What is my name?" in provider.last_prompt


def test_user_message_is_saved_before_ai_generation():
    provider = FakeAIProvider()
    manager = FakeConversationManager()

    assistant = create_running_assistant(provider, manager)

    assistant.respond("Hello FRIDAY")

    assert manager.messages[0] == {
        "role": "user",
        "content": "Hello FRIDAY",
    }


def test_assistant_response_is_saved_after_generation():
    provider = FakeAIProvider(response="Hello Jeel!")
    manager = FakeConversationManager()

    assistant = create_running_assistant(provider, manager)

    assistant.respond("Hello FRIDAY")

    assert manager.messages[-1] == {
        "role": "assistant",
        "content": "Hello Jeel!",
    }


def test_system_prompt_is_forwarded_to_provider():
    provider = FakeAIProvider()
    assistant = create_running_assistant(provider)

    assistant.respond(
        "Hello",
        system_prompt="You are FRIDAY.",
    )

    assert provider.last_system_prompt == "You are FRIDAY."


def test_failed_ai_request_does_not_save_assistant_response():
    provider = FakeAIProvider(should_fail=True)
    manager = FakeConversationManager()

    assistant = create_running_assistant(provider, manager)

    with pytest.raises(RuntimeError, match="couldn't generate"):
        assistant.respond("Hello FRIDAY")

    assert len(manager.messages) == 1
    assert manager.messages[0]["role"] == "user"


def test_retry_does_not_duplicate_user_message():
    provider = FakeAIProvider(response="Successful retry!")
    manager = FakeConversationManager()

    manager.messages.append({
        "role": "user",
        "content": "Remember my project name is FRIDAY.",
    })

    assistant = create_running_assistant(provider, manager)

    response = assistant.retry_last_response()

    assert response == "Successful retry!"
    assert len(manager.messages) == 2
    assert manager.messages[0]["role"] == "user"
    assert manager.messages[1]["role"] == "assistant"


def test_retry_uses_previous_conversation_context():
    provider = FakeAIProvider()
    manager = FakeConversationManager()

    manager.messages.extend([
        {
            "role": "user",
            "content": "My name is Jeel.",
        },
        {
            "role": "assistant",
            "content": "Nice to meet you, Jeel.",
        },
        {
            "role": "user",
            "content": "What is my name?",
        },
    ])

    assistant = create_running_assistant(provider, manager)
    assistant.retry_last_response()

    assert "My name is Jeel." in provider.last_prompt
    assert "What is my name?" in provider.last_prompt


def test_retry_rejects_when_no_unanswered_message_exists():
    provider = FakeAIProvider()
    manager = FakeConversationManager()

    manager.messages.extend([
        {
            "role": "user",
            "content": "Hello.",
        },
        {
            "role": "assistant",
            "content": "Hello!",
        },
    ])

    assistant = create_running_assistant(provider, manager)

    with pytest.raises(RuntimeError, match="couldn't retry"):
        assistant.retry_last_response()


def test_failed_retry_does_not_add_duplicate_messages():
    provider = FakeAIProvider(should_fail=True)
    manager = FakeConversationManager()

    manager.messages.append({
        "role": "user",
        "content": "Retry this message.",
    })

    assistant = create_running_assistant(provider, manager)

    with pytest.raises(RuntimeError, match="couldn't retry"):
        assistant.retry_last_response()

    assert len(manager.messages) == 1
    assert manager.messages[0]["role"] == "user"

def test_assistant_rejects_empty_messages():
    assistant = create_running_assistant()

    with pytest.raises(ValueError, match="Message cannot be empty"):
        assistant.respond("   ")


def test_assistant_requires_running_state():
    assistant = FridayAssistant(
        ai_provider=FakeAIProvider(),
        conversation_manager=FakeConversationManager(),
    )

    with pytest.raises(RuntimeError, match="must be running"):
        assistant.respond("Hello")
