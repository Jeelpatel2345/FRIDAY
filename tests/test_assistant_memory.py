
from app.core.assistant import FridayAssistant
from app.memory.database import Database
from app.memory.user_memory_repository import UserMemoryRepository


class FakeAIProvider:
    """Fake provider that captures the prompt sent by FRIDAY."""

    def __init__(self):
        self.last_prompt = None
        self.last_system_prompt = None

    def generate_response(self, prompt, system_prompt=None):
        self.last_prompt = prompt
        self.last_system_prompt = system_prompt
        return "Hello! I am FRIDAY."


def create_assistant(tmp_path):
    database_url = (
        f"sqlite:///{(tmp_path / 'assistant_memory.db').as_posix()}"
    )

    database = Database(database_url)
    database.initialize()

    memory_repository = UserMemoryRepository(database)
    provider = FakeAIProvider()

    assistant = FridayAssistant(
        ai_provider=provider,
        user_memory_repository=memory_repository,
    )

    assistant.start()

    return database, assistant, memory_repository, provider


def test_assistant_receives_saved_memory(tmp_path):
    database, assistant, repository, provider = create_assistant(tmp_path)

    try:
        repository.save("name", "My name is Jeel")

        assistant.respond("Hello FRIDAY")

        assert provider.last_system_prompt is not None
        assert "My name is Jeel" in provider.last_system_prompt

    finally:
        assistant.stop()
        database.close()


def test_assistant_receives_multiple_memories(tmp_path):
    database, assistant, repository, provider = create_assistant(tmp_path)

    try:
        repository.save("name", "My name is Jeel")
        repository.save("project", "I am developing FRIDAY")

        assistant.respond("What do you know about me?")

        assert "My name is Jeel" in provider.last_system_prompt
        assert "I am developing FRIDAY" in provider.last_system_prompt

    finally:
        assistant.stop()
        database.close()


def test_assistant_works_without_memory_repository():
    provider = FakeAIProvider()

    assistant = FridayAssistant(ai_provider=provider)

    try:
        assistant.start()

        response = assistant.respond("Hello FRIDAY")

        assert response == "Hello! I am FRIDAY."
        assert provider.last_system_prompt is not None

    finally:
        assistant.stop()


def test_assistant_memory_status(tmp_path):
    database, assistant, repository, provider = create_assistant(tmp_path)

    try:
        status = assistant.get_status()

        assert status["memory_enabled"] is True

    finally:
        assistant.stop()
        database.close()


def test_assistant_uses_updated_memory(tmp_path):
    database, assistant, repository, provider = create_assistant(tmp_path)

    try:
        repository.save("name", "My name is Jeel")

        assistant.respond("Hello")

        assert "My name is Jeel" in provider.last_system_prompt

        repository.save("name", "My name is Jeel Patel")

        assistant.respond("Hello again")

        assert "My name is Jeel Patel" in provider.last_system_prompt

    finally:
        assistant.stop()
        database.close()
