
import pytest

from app.memory.conversation_repository import ConversationRepository
from app.memory.database import Database


@pytest.fixture
def repository(tmp_path):
    database_path = tmp_path / "test_titles.db"
    database_url = f"sqlite:///{database_path.as_posix()}"

    database = Database(database_url)
    database.initialize()

    repo = ConversationRepository(database)

    yield repo

    database.close()


def test_first_user_message_generates_title(repository):
    conversation = repository.create_conversation()

    repository.add_message(
        conversation.id,
        "user",
        "I want to learn Python programming.",
    )

    updated = repository.get_conversation(conversation.id)

    assert updated.title == "I want to learn Python programming"


def test_later_messages_do_not_overwrite_title(repository):
    conversation = repository.create_conversation()

    repository.add_message(
        conversation.id,
        "user",
        "I want to learn Python programming.",
    )

    repository.add_message(
        conversation.id,
        "user",
        "Now explain Java programming.",
    )

    updated = repository.get_conversation(conversation.id)

    assert updated.title == "I want to learn Python programming"


def test_custom_title_is_preserved(repository):
    conversation = repository.create_conversation(
        "My Programming Journey"
    )

    repository.add_message(
        conversation.id,
        "user",
        "Teach me Python.",
    )

    updated = repository.get_conversation(conversation.id)

    assert updated.title == "My Programming Journey"


def test_manually_renamed_title_is_preserved(repository):
    conversation = repository.create_conversation()

    repository.add_message(
        conversation.id,
        "user",
        "I want to learn Python.",
    )

    repository.rename_conversation(
        conversation.id,
        "Python Learning Project",
    )

    repository.add_message(
        conversation.id,
        "user",
        "Now teach me functions.",
    )

    updated = repository.get_conversation(conversation.id)

    assert updated.title == "Python Learning Project"


def test_assistant_message_does_not_generate_title(repository):
    conversation = repository.create_conversation()

    repository.add_message(
        conversation.id,
        "assistant",
        "Hello! How can I help?",
    )

    updated = repository.get_conversation(conversation.id)

    assert updated.title == "New Conversation"


def test_title_survives_conversation_retrieval(repository):
    conversation = repository.create_conversation()

    repository.add_message(
        conversation.id,
        "user",
        "Explain machine learning.",
    )

    retrieved = repository.get_conversation(conversation.id)

    assert retrieved is not None
    assert retrieved.title == "Explain machine learning"
