
import pytest

from app.bootstrap import FridayApplication
from app.core.config import settings


@pytest.fixture
def application(tmp_path, monkeypatch):
    """Create FRIDAY with an isolated temporary database."""

    test_database = tmp_path / "test_friday.db"

    database_url = f"sqlite:///{test_database.as_posix()}"

    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        database_url,
    )

    app = FridayApplication()

    yield app

    app.shutdown()


def test_conversation_services_are_registered(application):
    assert (
        application.services.get("conversation_repository")
        is application.conversation_repository
    )

    assert (
        application.services.get("conversation_manager")
        is application.conversation_manager
    )


def test_assistant_receives_conversation_manager(application):
    assert (
        application.assistant.conversation_manager
        is application.conversation_manager
    )


def test_startup_creates_active_conversation(application):
    application.start()

    conversation = (
        application.conversation_manager.get_active_conversation()
    )

    assert conversation is not None
    assert conversation.id is not None


def test_conversation_manager_survives_application_restart(application):
    application.start()

    first_conversation_id = (
        application.conversation_manager.active_conversation_id
    )

    application.shutdown()
    application.start()

    assert (
        application.conversation_manager.active_conversation_id
        == first_conversation_id
    )


def test_conversation_is_persisted_in_database(application):
    application.start()

    conversation_id = (
        application.conversation_manager.active_conversation_id
    )

    application.conversation_repository.add_message(
        conversation_id,
        "user",
        "Hello FRIDAY",
    )

    messages = application.conversation_repository.get_messages(
        conversation_id
    )

    assert len(messages) == 1
    assert messages[0].content == "Hello FRIDAY"
