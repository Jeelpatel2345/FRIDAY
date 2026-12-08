
import json

import pytest

from app.memory.conversation_transfer import ConversationTransfer

@pytest.fixture
def manager():
    from app.ai.conversation_manager import ConversationManager
    from app.memory.database import Database
    from app.memory.conversation_repository import ConversationRepository

    database = Database("sqlite:///:memory:")
    database.initialize()

    repository = ConversationRepository(database)
    conversation_manager = ConversationManager(repository)

    yield conversation_manager

    database.close()

def test_export_and_import_conversation(manager, tmp_path):
    conversation = manager.start_conversation("FRIDAY Project")
    manager.add_user_message("Hello FRIDAY")
    manager.add_assistant_message("Hello! How can I help?")

    transfer = ConversationTransfer(manager.repository)
    export_path = tmp_path / "conversation.json"

    transfer.export_conversation(
        conversation.id,
        export_path,
    )

    imported = transfer.import_conversation(export_path)

    assert imported.title == "FRIDAY Project"

    messages = manager.repository.get_messages(imported.id)

    assert len(messages) == 2
    assert messages[0].content == "Hello FRIDAY"
    assert messages[1].content == "Hello! How can I help?"


def test_export_missing_conversation(manager, tmp_path):
    transfer = ConversationTransfer(manager.repository)

    with pytest.raises(LookupError):
        transfer.export_conversation(
            "missing-id",
            tmp_path / "missing.json",
        )


def test_import_missing_file(manager, tmp_path):
    transfer = ConversationTransfer(manager.repository)

    with pytest.raises(FileNotFoundError):
        transfer.import_conversation(
            tmp_path / "missing.json"
        )


def test_import_invalid_json(manager, tmp_path):
    transfer = ConversationTransfer(manager.repository)
    source = tmp_path / "invalid.json"
    source.write_text("{invalid json", encoding="utf-8")

    with pytest.raises(ValueError):
        transfer.import_conversation(source)


def test_import_unsupported_version(manager, tmp_path):
    transfer = ConversationTransfer(manager.repository)
    source = tmp_path / "wrong_version.json"

    source.write_text(
        json.dumps({
            "format_version": 999,
            "title": "Test",
            "messages": [],
        }),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        transfer.import_conversation(source)


def test_import_invalid_message_role(manager, tmp_path):
    transfer = ConversationTransfer(manager.repository)
    source = tmp_path / "invalid_role.json"

    source.write_text(
        json.dumps({
            "format_version": 1,
            "title": "Test",
            "messages": [
                {"role": "unknown", "content": "Hello"}
            ],
        }),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        transfer.import_conversation(source)


def test_import_empty_message(manager, tmp_path):
    transfer = ConversationTransfer(manager.repository)
    source = tmp_path / "empty_message.json"

    source.write_text(
        json.dumps({
            "format_version": 1,
            "title": "Test",
            "messages": [
                {"role": "user", "content": "   "}
            ],
        }),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        transfer.import_conversation(source)


def test_export_rejects_non_json_destination(manager, tmp_path):
    conversation = manager.start_conversation("Test")
    transfer = ConversationTransfer(manager.repository)

    with pytest.raises(ValueError):
        transfer.export_conversation(
            conversation.id,
            tmp_path / "conversation.txt",
        )
