
import pytest

from app.memory.database import Database
from app.memory.conversation_repository import ConversationRepository


@pytest.fixture
def repository():
    database = Database("sqlite:///:memory:")
    database.initialize()

    repo = ConversationRepository(database)

    yield repo

    database.close()


def test_create_conversation(repository):
    conversation = repository.create_conversation()

    assert conversation.id is not None
    assert conversation.title == "New Conversation"


def test_create_conversation_with_title(repository):
    conversation = repository.create_conversation("Python Learning")

    assert conversation.title == "Python Learning"


def test_reject_empty_title(repository):
    with pytest.raises(ValueError):
        repository.create_conversation("  ")


def test_add_user_message(repository):
    conversation = repository.create_conversation()

    message = repository.add_message(
        conversation.id,
        "user",
        "Hello FRIDAY",
    )

    assert message.role == "user"
    assert message.content == "Hello FRIDAY"


def test_add_assistant_message(repository):
    conversation = repository.create_conversation()

    message = repository.add_message(
        conversation.id,
        "assistant",
        "Hello! How can I help?",
    )

    assert message.role == "assistant"


def test_message_updates_conversation_title(repository):
    conversation = repository.create_conversation()

    repository.add_message(
        conversation.id,
        "user",
        "Explain Python",
    )

    updated = repository.get_conversation(conversation.id)

    assert updated.title == "Explain Python"


def test_get_conversation_history(repository):
    conversation = repository.create_conversation()

    repository.add_message(
        conversation.id,
        "user",
        "Hello",
    )

    repository.add_message(
        conversation.id,
        "assistant",
        "Hi there!",
    )

    result = repository.get_conversation(conversation.id)

    assert len(result.messages) == 2
    assert result.messages[0].role == "user"
    assert result.messages[1].role == "assistant"


def test_get_messages_in_order(repository):
    conversation = repository.create_conversation()

    repository.add_message(conversation.id, "user", "First")
    repository.add_message(conversation.id, "assistant", "Second")

    messages = repository.get_messages(conversation.id)

    assert [message.content for message in messages] == [
        "First",
        "Second",
    ]


def test_list_conversations(repository):
    repository.create_conversation("First")
    repository.create_conversation("Second")

    conversations = repository.list_conversations()

    assert len(conversations) == 2


def test_rename_conversation(repository):
    conversation = repository.create_conversation()

    updated = repository.rename_conversation(
        conversation.id,
        "New Title",
    )

    assert updated.title == "New Title"


def test_rename_missing_conversation(repository):
    result = repository.rename_conversation(
        "missing-id",
        "New Title",
    )

    assert result is None


def test_delete_conversation(repository):
    conversation = repository.create_conversation()

    repository.add_message(
        conversation.id,
        "user",
        "Hello",
    )

    deleted = repository.delete_conversation(conversation.id)

    assert deleted is True
    assert repository.get_conversation(conversation.id) is None


def test_delete_missing_conversation(repository):
    assert repository.delete_conversation("missing-id") is False


def test_reject_invalid_role(repository):
    conversation = repository.create_conversation()

    with pytest.raises(ValueError):
        repository.add_message(
            conversation.id,
            "unknown",
            "Hello",
        )


def test_reject_empty_message(repository):
    conversation = repository.create_conversation()

    with pytest.raises(ValueError):
        repository.add_message(
            conversation.id,
            "user",
            "  ",
        )


def test_reject_invalid_pagination(repository):
    with pytest.raises(ValueError):
        repository.list_conversations(limit=0)
