
import json

import pytest

from app.memory.database import Database
from app.memory.conversation_repository import ConversationRepository
from app.memory.conversation_transfer import ConversationTransfer


@pytest.fixture
def transfer(tmp_path):
    database_path = tmp_path / "test_transfer.db"
    database_url = f"sqlite:///{database_path.as_posix()}"

    database = Database(database_url)
    database.initialize()

    repository = ConversationRepository(database)
    service = ConversationTransfer(repository)

    yield service

    database.close()


def valid_data():
    return {
        "format_version": 1,
        "title": "Test Conversation",
        "messages": [
            {
                "role": "user",
                "content": "Hello FRIDAY",
            },
            {
                "role": "assistant",
                "content": "Hello! How can I help?",
            },
        ],
    }


def test_valid_conversation_data_is_accepted(transfer):
    transfer._validate_data(valid_data())


def test_boolean_format_version_is_rejected(transfer):
    data = valid_data()
    data["format_version"] = True

    with pytest.raises(ValueError):
        transfer._validate_data(data)


def test_invalid_message_role_type_is_rejected(transfer):
    data = valid_data()
    data["messages"][0]["role"] = 123

    with pytest.raises(ValueError):
        transfer._validate_data(data)


def test_invalid_message_role_is_rejected(transfer):
    data = valid_data()
    data["messages"][0]["role"] = "admin"

    with pytest.raises(ValueError):
        transfer._validate_data(data)


def test_non_string_message_content_is_rejected(transfer):
    data = valid_data()
    data["messages"][0]["content"] = 123

    with pytest.raises(ValueError):
        transfer._validate_data(data)


def test_empty_message_content_is_rejected(transfer):
    data = valid_data()
    data["messages"][0]["content"] = "   "

    with pytest.raises(ValueError):
        transfer._validate_data(data)


def test_overlong_conversation_title_is_rejected(transfer):
    data = valid_data()
    data["title"] = "A" * (transfer.MAX_TITLE_LENGTH + 1)

    with pytest.raises(ValueError):
        transfer._validate_data(data)


def test_too_many_messages_are_rejected(transfer):
    data = valid_data()
    data["messages"] = [
        {"role": "user", "content": "Hello"}
    ] * (transfer.MAX_MESSAGES + 1)

    with pytest.raises(ValueError):
        transfer._validate_data(data)


def test_import_rejects_invalid_json(transfer, tmp_path):
    source = tmp_path / "invalid.json"
    source.write_text("{invalid json}", encoding="utf-8")

    with pytest.raises(ValueError):
        transfer.import_conversation(source)


def test_import_rejects_unsupported_file_type(transfer, tmp_path):
    source = tmp_path / "conversation.txt"
    source.write_text("test", encoding="utf-8")

    with pytest.raises(ValueError):
        transfer.import_conversation(source)


def test_export_rejects_oversized_file(transfer, tmp_path):
    conversation = transfer.repository.create_conversation(
        "Large Export Test"
    )

    transfer.repository.add_message(
        conversation.id,
        "user",
        "This is a test message.",
    )

    transfer.MAX_FILE_SIZE = 100

    destination = tmp_path / "large_export.json"

    with pytest.raises(ValueError):
        transfer.export_conversation(
            conversation.id,
            destination,
        )

    assert not destination.exists()


def test_failed_import_does_not_leave_partial_conversation(
    transfer,
    tmp_path,
    monkeypatch,
):
    source = tmp_path / "conversation.json"
    source.write_text(
        json.dumps(valid_data()),
        encoding="utf-8",
    )

    original_add_message = transfer.repository.add_message
    call_count = 0

    def failing_add_message(*args, **kwargs):
        nonlocal call_count
        call_count += 1

        if call_count == 2:
            raise RuntimeError("Simulated database failure")

        return original_add_message(*args, **kwargs)

    monkeypatch.setattr(
        transfer.repository,
        "add_message",
        failing_add_message,
    )

    with pytest.raises(RuntimeError):
        transfer.import_conversation(source)

    assert transfer.repository.list_conversations() == []
