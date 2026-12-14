
import pytest

from types import SimpleNamespace

from app.core.assistant import FridayAssistant


# ============================================================
# FAKE PROVIDERS AND TEST HELPERS
# ============================================================

class FakeAIProvider:
    def __init__(self, response="Hello from AI!"):
        self.response = response
        self.last_prompt = None
        self.last_system_prompt = None

    def generate_response(self, prompt, system_prompt=None):
        self.last_prompt = prompt
        self.last_system_prompt = system_prompt
        return self.response


class FakeConversationManager:
    def __init__(self):
        self.active_conversation_id = None
        self.messages = []

    def start_conversation(self):
        self.active_conversation_id = "test-conversation"
        return SimpleNamespace(id=self.active_conversation_id)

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


class FakeMemoryExtractor:
    def __init__(self, should_fail=False):
        self.received_text = None
        self.call_count = 0
        self.should_fail = should_fail

    def extract(self, conversation_text):
        self.call_count += 1
        self.received_text = conversation_text

        if self.should_fail:
            raise RuntimeError("Memory extraction failed.")

        return []

class FakeUserMemoryRepository:
    def __init__(self, memories=None):
        self.memories = memories or []

    def get_all(self):
        return list(self.memories)
    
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


# ============================================================
# ASSISTANT INITIALIZATION AND LIFECYCLE
# ============================================================

def test_assistant_initial_state():
    assistant = FridayAssistant()

    assert assistant.is_running is False


def test_assistant_start():
    assistant = FridayAssistant()

    response = assistant.start()

    assert assistant.is_running is True
    assert "FRIDAY" in response

def test_assistant_injects_saved_memories_into_system_prompt():
    provider = FakeAIProvider("Hello!")
    memory_repository = FakeUserMemoryRepository(
        memories=[
            SimpleNamespace(
                category="preferences",
                memory_key="preferred_language",
                content="User prefers Python examples.",
                source="automatic",
            ),
            SimpleNamespace(
                category="projects",
                memory_key="current_project",
                content="User is developing FRIDAY.",
                source="user",
            ),
        ]
    )

    assistant = FridayAssistant(
        ai_provider=provider,
        user_memory_repository=memory_repository,
    )

    assistant.start()
    assistant.respond("Give me an example.")

    assert "LONG-TERM USER MEMORY" in provider.last_system_prompt
    assert "User prefers Python examples." in provider.last_system_prompt
    assert "User is developing FRIDAY." in provider.last_system_prompt


def test_assistant_does_not_add_memory_section_when_no_memories_exist():
    provider = FakeAIProvider("Hello!")

    memory_repository = FakeUserMemoryRepository()

    assistant = FridayAssistant(
        ai_provider=provider,
        user_memory_repository=memory_repository,
    )

    assistant.start()
    assistant.respond("Hello FRIDAY")

    assert "LONG-TERM USER MEMORY" not in provider.last_system_prompt
    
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


# ============================================================
# AI RESPONSE TESTS
# ============================================================

def test_assistant_generates_ai_response():
    provider = FakeAIProvider("Hello! How can I help?")
    assistant = FridayAssistant(ai_provider=provider)

    assistant.start()

    response = assistant.respond("Hello FRIDAY")

    assert response == "Hello! How can I help?"
    assert provider.last_prompt == "Hello FRIDAY"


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


def test_assistant_passes_system_prompt():
    provider = FakeAIProvider()
    assistant = FridayAssistant(ai_provider=provider)

    assistant.start()

    assistant.respond(
        "Hello",
        system_prompt="You are a helpful assistant.",
    )

    assert provider.last_system_prompt == "You are a helpful assistant."


# ============================================================
# AUTOMATION TESTS
# ============================================================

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


# ============================================================
# CONVERSATION HISTORY TESTS
# ============================================================

def test_assistant_includes_previous_messages_in_ai_context():
    provider = FakeAIProvider("The answer is 42.")
    manager = FakeConversationManager()

    manager.messages = [
        {"role": "user", "content": "What is Python?"},
        {
            "role": "assistant",
            "content": "Python is a programming language.",
        },
    ]

    assistant = FridayAssistant(
        ai_provider=provider,
        conversation_manager=manager,
    )

    assistant.start()

    response = assistant.respond("Give me an example.")

    assert response == "The answer is 42."
    assert "What is Python?" in provider.last_prompt
    assert "Python is a programming language." in provider.last_prompt
    assert "Give me an example." in provider.last_prompt


def test_assistant_saves_ai_response_to_conversation_history():
    provider = FakeAIProvider("Python is easy to learn.")
    manager = FakeConversationManager()

    assistant = FridayAssistant(
        ai_provider=provider,
        conversation_manager=manager,
    )

    assistant.start()

    response = assistant.respond("Is Python easy to learn?")

    assert response == "Python is easy to learn."

    assert manager.messages[-2] == {
        "role": "user",
        "content": "Is Python easy to learn?",
    }

    assert manager.messages[-1] == {
        "role": "assistant",
        "content": "Python is easy to learn.",
    }


def test_assistant_maintains_context_across_multiple_turns():
    provider = FakeAIProvider("Python is a programming language.")
    manager = FakeConversationManager()

    assistant = FridayAssistant(
        ai_provider=provider,
        conversation_manager=manager,
    )

    assistant.start()

    first_response = assistant.respond("What is Python?")

    assert first_response == "Python is a programming language."

    provider.response = "Here is a simple Python example."

    second_response = assistant.respond("Give me an example.")

    assert second_response == "Here is a simple Python example."
    assert "What is Python?" in provider.last_prompt
    assert "Python is a programming language." in provider.last_prompt
    assert "Give me an example." in provider.last_prompt


def test_assistant_handles_topic_change_in_same_conversation():
    provider = FakeAIProvider("Python is a programming language.")
    manager = FakeConversationManager()

    assistant = FridayAssistant(
        ai_provider=provider,
        conversation_manager=manager,
    )

    assistant.start()

    assistant.respond("What is Python?")

    provider.response = "A computer network connects devices."

    response = assistant.respond("Explain computer networks.")

    assert response == "A computer network connects devices."
    assert "What is Python?" in provider.last_prompt
    assert "Explain computer networks." in provider.last_prompt
    assert "changes the subject" in provider.last_prompt


def test_assistant_preserves_message_order_across_multiple_turns():
    provider = FakeAIProvider("First answer.")
    manager = FakeConversationManager()

    assistant = FridayAssistant(
        ai_provider=provider,
        conversation_manager=manager,
    )

    assistant.start()

    assistant.respond("First question.")

    provider.response = "Second answer."
    assistant.respond("Second question.")

    assert manager.messages == [
        {"role": "user", "content": "First question."},
        {"role": "assistant", "content": "First answer."},
        {"role": "user", "content": "Second question."},
        {"role": "assistant", "content": "Second answer."},
    ]


# ============================================================
# CONVERSATION PROMPT TESTS
# ============================================================

def test_conversation_prompt_includes_follow_up_instructions():
    context = [
        {"role": "user", "content": "What is Python?"},
        {
            "role": "assistant",
            "content": "Python is a programming language.",
        },
        {"role": "user", "content": "Give me an example."},
    ]

    prompt = FridayAssistant._build_conversation_prompt(context)

    assert "follow-up questions" in prompt
    assert "conversation history" in prompt.lower()
    assert "Give me an example." in prompt
    assert "What is Python?" in prompt


def test_conversation_prompt_preserves_message_order():
    context = [
        {"role": "user", "content": "Explain Flutter."},
        {"role": "assistant", "content": "Flutter is a UI toolkit."},
        {"role": "user", "content": "What about React Native?"},
    ]

    prompt = FridayAssistant._build_conversation_prompt(context)

    flutter_position = prompt.index("Explain Flutter.")
    answer_position = prompt.index("Flutter is a UI toolkit.")
    react_position = prompt.index("What about React Native?")

    assert flutter_position < answer_position < react_position


def test_conversation_prompt_handles_topic_changes():
    context = [
        {"role": "user", "content": "Explain Python."},
        {
            "role": "assistant",
            "content": "Python is a programming language.",
        },
        {
            "role": "user",
            "content": "Now explain computer networks.",
        },
    ]

    prompt = FridayAssistant._build_conversation_prompt(context)

    assert "changes the subject" in prompt
    assert "Now explain computer networks." in prompt


# ============================================================
# AUTOMATIC MEMORY LEARNING TESTS
# ============================================================

def test_assistant_extracts_memory_after_saving_ai_response():
    provider = FakeAIProvider("FRIDAY is ready to help.")
    manager = FakeConversationManager()
    extractor = FakeMemoryExtractor()

    assistant = FridayAssistant(
        ai_provider=provider,
        conversation_manager=manager,
        memory_extractor=extractor,
    )

    assistant.start()

    response = assistant.respond("I prefer Python examples.")

    assert response == "FRIDAY is ready to help."
    assert extractor.call_count == 1

    assert "USER: I prefer Python examples." in extractor.received_text
    assert "ASSISTANT: FRIDAY is ready to help." in extractor.received_text

    assert manager.messages[-1] == {
        "role": "assistant",
        "content": "FRIDAY is ready to help.",
    }


def test_memory_extraction_failure_does_not_interrupt_response():
    provider = FakeAIProvider("FRIDAY response is successful.")
    manager = FakeConversationManager()
    extractor = FakeMemoryExtractor(should_fail=True)

    assistant = FridayAssistant(
        ai_provider=provider,
        conversation_manager=manager,
        memory_extractor=extractor,
    )

    assistant.start()

    response = assistant.respond("I prefer concise answers.")

    assert response == "FRIDAY response is successful."
    assert extractor.call_count == 1

    assert manager.messages[-1]["content"] == (
        "FRIDAY response is successful."
    )


def test_assistant_skips_memory_extraction_without_conversation_manager():
    provider = FakeAIProvider("Hello!")
    extractor = FakeMemoryExtractor()

    assistant = FridayAssistant(
        ai_provider=provider,
        memory_extractor=extractor,
    )

    assistant.start()

    response = assistant.respond("Hello FRIDAY")

    assert response == "Hello!"
    assert extractor.call_count == 0


# ============================================================
# INPUT VALIDATION AND ERROR HANDLING
# ============================================================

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

    with pytest.raises(
        RuntimeError,
        match="couldn't generate a response",
    ):
        assistant.respond("Hello")
