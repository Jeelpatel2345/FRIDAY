
import pytest

from app.ai.conversation_manager import ConversationManager
from app.memory.database import Database
from app.memory.conversation_repository import ConversationRepository


@pytest.fixture
def manager():
    database = Database("sqlite:///:memory:")
    database.initialize()

    repository = ConversationRepository(database)
    conversation_manager = ConversationManager(repository)

    yield conversation_manager

    database.close()


def test_start_conversation(manager):
    conversation = manager.start_conversation("Test")

    assert conversation.title == "Test"
    assert manager.active_conversation_id == conversation.id


def test_rename_conversation(manager):
    conversation = manager.start_conversation("Old Title")

    renamed = manager.rename_conversation(
        conversation.id,
        "New Title",
    )

    assert renamed is not None
    assert renamed.title == "New Title"


def test_delete_conversation(manager):
    conversation = manager.start_conversation("Test")

    result = manager.delete_conversation(conversation.id)

    assert result is True
    assert manager.active_conversation_id is None
    assert manager.repository.get_conversation(conversation.id) is None


def test_delete_inactive_conversation_preserves_active(manager):
    first = manager.start_conversation("First")
    second = manager.start_conversation("Second")

    result = manager.delete_conversation(first.id)

    assert result is True
    assert manager.active_conversation_id == second.id


def test_rename_missing_conversation(manager):
    result = manager.rename_conversation(
        "missing-id",
        "New Title",
    )

    assert result is None


def test_get_active_conversation(manager):
    created = manager.start_conversation("Test")

    active = manager.get_active_conversation()

    assert active.id == created.id


def test_add_user_message(manager):
    manager.start_conversation()

    message = manager.add_user_message("Hello")

    assert message.role == "user"
    assert message.content == "Hello"


def test_add_assistant_message(manager):
    manager.start_conversation()

    message = manager.add_assistant_message("Hi!")

    assert message.role == "assistant"


def test_get_history(manager):
    manager.start_conversation()

    manager.add_user_message("Hello")
    manager.add_assistant_message("Hi!")

    history = manager.get_history()

    assert len(history) == 2


def test_get_context(manager):
    manager.start_conversation()

    manager.add_user_message("Hello")
    manager.add_assistant_message("Hi!")

    context = manager.get_context()

    assert len(context) == 2
    assert context[0]["role"] == "user"
    assert context[1]["role"] == "assistant"


def test_context_limit(manager):
    manager.max_context_messages = 2
    manager.start_conversation()

    manager.add_user_message("First")
    manager.add_assistant_message("Second")
    manager.add_user_message("Third")

    context = manager.get_context()

    assert len(context) == 2
    assert context[0]["content"] == "Second"
    assert context[1]["content"] == "Third"


def test_search_conversations_by_title(manager):
    manager.start_conversation("FRIDAY Development")

    results = manager.search_conversations("FRIDAY")

    assert len(results) == 1
    assert results[0].title == "FRIDAY Development"


def test_search_conversations_by_message(manager):
    manager.start_conversation("My Project")
    manager.add_user_message("Building a virtual assistant")

    results = manager.search_conversations("virtual assistant")

    assert len(results) == 1
    assert results[0].title == "My Project"


def test_search_messages(manager):
    manager.start_conversation("Chat One")
    manager.add_user_message("Python development is interesting")
    manager.add_assistant_message("Python is a powerful language")

    results = manager.search_messages("Python")

    assert len(results) == 2


def test_search_returns_empty_results(manager):
    manager.start_conversation("Test")

    results = manager.search_conversations("nonexistent")

    assert results == []


def test_search_rejects_empty_query(manager):
    with pytest.raises(ValueError):
        manager.search_conversations("   ")

    with pytest.raises(ValueError):
        manager.search_messages("")

def test_switch_conversation(manager):
    first = manager.start_conversation("First")
    second = manager.start_conversation("Second")

    manager.switch_conversation(first.id)

    assert manager.active_conversation_id == first.id


class FakeSettingsStore:
    def __init__(self, values=None):
        self.values = values or {}

    def get(self, key):
        return self.values.get(key)

    def set(self, key, value):
        self.values[key] = value

    def delete(self, key):
        self.values.pop(key, None)


def test_invalid_context_character_limit():
    with pytest.raises(ValueError):
        ConversationManager(
            repository=None,
            max_context_characters=0,
        )


def test_save_active_conversation_id():
    database = Database("sqlite:///:memory:")
    database.initialize()

    try:
        repository = ConversationRepository(database)
        settings = FakeSettingsStore()
        manager = ConversationManager(
            repository,
            settings_store=settings,
        )

        conversation = manager.start_conversation("Saved")

        assert settings.get(manager.ACTIVE_CONVERSATION_KEY) == conversation.id

        manager.active_conversation_id = None
        manager._save_active_conversation_id()

        assert settings.get(manager.ACTIVE_CONVERSATION_KEY) is None
    finally:
        database.close()


def test_restore_active_conversation():
    database = Database("sqlite:///:memory:")
    database.initialize()

    try:
        repository = ConversationRepository(database)
        settings = FakeSettingsStore()
        manager = ConversationManager(
            repository,
            settings_store=settings,
        )

        conversation = manager.start_conversation("Restore me")

        restored_manager = ConversationManager(
            repository,
            settings_store=settings,
        )

        assert restored_manager.restore_active_conversation() is True
        assert restored_manager.active_conversation_id == conversation.id
    finally:
        database.close()


@pytest.mark.parametrize("saved_value", [None, "", "   ", 123])
def test_restore_invalid_saved_conversation_id(saved_value):
    database = Database("sqlite:///:memory:")
    database.initialize()

    try:
        repository = ConversationRepository(database)
        settings = FakeSettingsStore({
            ConversationManager.ACTIVE_CONVERSATION_KEY: saved_value
        })
        manager = ConversationManager(
            repository,
            settings_store=settings,
        )

        assert manager.restore_active_conversation() is False
        assert manager.active_conversation_id is None
        assert settings.get(manager.ACTIVE_CONVERSATION_KEY) is None
    finally:
        database.close()


def test_restore_missing_conversation():
    database = Database("sqlite:///:memory:")
    database.initialize()

    try:
        repository = ConversationRepository(database)
        settings = FakeSettingsStore({
            ConversationManager.ACTIVE_CONVERSATION_KEY: "missing-id"
        })
        manager = ConversationManager(
            repository,
            settings_store=settings,
        )

        assert manager.restore_active_conversation() is False
        assert manager.active_conversation_id is None
        assert settings.get(manager.ACTIVE_CONVERSATION_KEY) is None
    finally:
        database.close()


def test_restore_without_settings_store(manager):
    assert manager.restore_active_conversation() is False


def test_get_active_conversation_without_active_id(manager):
    assert manager.get_active_conversation() is None


def test_context_character_limit_truncates_latest_message(manager):
    manager.max_context_characters = 5
    manager.start_conversation()
    manager.add_user_message("Hello world")

    context = manager.get_context()

    assert context == [
        {"role": "user", "content": "world"}
    ]


def test_context_character_limit_preserves_recent_messages(manager):
    manager.max_context_characters = 10
    manager.start_conversation()
    manager.add_user_message("Old")
    manager.add_assistant_message("Recent")

    context = manager.get_context()

    assert context == [
        {"role": "user", "content": "Old"},
        {"role": "assistant", "content": "Recent"},
    ]



def test_context_character_limit_stops_at_older_message(manager):
    manager.max_context_characters = 10
    manager.start_conversation()
    manager.add_assistant_message("123456")
    manager.add_user_message("Recent")

    context = manager.get_context()

    assert context == [
        {"role": "user", "content": "Recent"}
    ]



def test_context_stops_when_character_limit_is_exact(manager):
    manager.max_context_characters = 5
    manager.start_conversation()
    manager.add_user_message("A")
    manager.add_assistant_message("12345")

    context = manager.get_context()

    assert context == [
        {"role": "assistant", "content": "12345"}
    ]


def test_clear_active_conversation_when_repository_returns_false(manager):
    manager.start_conversation("Keep me")
    manager.repository.delete_conversation = lambda conversation_id: False

    result = manager.clear_active_conversation()

    assert result is False
    assert manager.active_conversation_id is not None


def test_switch_missing_conversation(manager):
    with pytest.raises(LookupError):
        manager.switch_conversation("missing-id")


def test_clear_active_conversation(manager):
    manager.start_conversation()
    manager.add_user_message("Hello")

    result = manager.clear_active_conversation()

    assert result is True
    assert manager.active_conversation_id is None


def test_list_conversations(manager):
    manager.start_conversation("First")
    manager.start_conversation("Second")

    conversations = manager.list_conversations()

    assert len(conversations) == 2


def test_requires_active_conversation(manager):
    with pytest.raises(RuntimeError):
        manager.add_user_message("Hello")


def test_invalid_context_limit():
    with pytest.raises(ValueError):
        ConversationManager(
            repository=None,
            max_context_messages=0,
        )
