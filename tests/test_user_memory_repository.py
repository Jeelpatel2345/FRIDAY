
import pytest

from app.memory.database import Database
from app.memory.user_memory_repository import UserMemoryRepository


@pytest.fixture
def memory_repository(tmp_path):
    database_path = tmp_path / "memory_test.db"
    database_url = f"sqlite:///{database_path.as_posix()}"

    database = Database(database_url)
    database.initialize()

    repository = UserMemoryRepository(database)

    yield repository

    database.close()


def test_save_and_get_memory(memory_repository):
    memory_repository.save(
        memory_key="name",
        content="My name is Jeel",
    )

    memory = memory_repository.get("name")

    assert memory is not None
    assert memory.memory_key == "name"
    assert memory.content == "My name is Jeel"


def test_update_existing_memory(memory_repository):
    memory_repository.save("name", "My name is Jeel")
    memory_repository.save("name", "My name is Jeel Patel")

    memories = memory_repository.get_all()

    assert len(memories) == 1
    assert memories[0].content == "My name is Jeel Patel"


def test_get_all_memories(memory_repository):
    memory_repository.save("name", "Jeel")
    memory_repository.save("project", "FRIDAY")

    memories = memory_repository.get_all()

    assert len(memories) == 2


def test_memory_defaults_to_user_source(memory_repository):
    memory = memory_repository.save("name", "My name is Jeel")

    assert memory.source == "user"


def test_save_automatic_memory(memory_repository):
    memory = memory_repository.save(
        "favorite_language",
        "Python",
        category="preference",
        source="automatic",
    )

    assert memory.source == "automatic"
    assert memory.category == "preference"


def test_automatic_memory_does_not_overwrite_user_memory(
    memory_repository,
):
    memory_repository.save(
        "name",
        "My name is Jeel",
        source="user",
    )

    memory = memory_repository.save(
        "name",
        "My name is another person",
        source="automatic",
    )

    assert memory.content == "My name is Jeel"
    assert memory.source == "user"


def test_user_memory_can_replace_automatic_memory(memory_repository):
    memory_repository.save(
        "favorite_language",
        "Java",
        source="automatic",
    )

    memory = memory_repository.save(
        "favorite_language",
        "Python",
        source="user",
    )

    assert memory.content == "Python"
    assert memory.source == "user"


def test_save_rejects_invalid_memory_source(memory_repository):
    with pytest.raises(ValueError):
        memory_repository.save(
            "name",
            "Jeel",
            source="unknown",
        )


def test_search_memory_by_content(memory_repository):
    memory_repository.save(
        "project",
        "I am developing FRIDAY using Python",
    )

    results = memory_repository.search("FRIDAY")

    assert len(results) == 1
    assert results[0].memory_key == "project"


def test_search_memory_by_key(memory_repository):
    memory_repository.save("favorite_language", "Python")

    results = memory_repository.search("favorite_language")

    assert len(results) == 1
    assert results[0].content == "Python"


def test_delete_memory(memory_repository):
    memory_repository.save("name", "Jeel")

    deleted = memory_repository.delete("name")

    assert deleted is True
    assert memory_repository.get("name") is None


def test_delete_nonexistent_memory(memory_repository):
    deleted = memory_repository.delete("unknown")

    assert deleted is False


def test_clear_all_memories(memory_repository):
    memory_repository.save("name", "Jeel")
    memory_repository.save("project", "FRIDAY")

    deleted_count = memory_repository.clear_all()

    assert deleted_count == 2
    assert memory_repository.get_all() == []


def test_save_rejects_empty_key(memory_repository):
    with pytest.raises(ValueError):
        memory_repository.save("", "Some information")


def test_save_rejects_empty_content(memory_repository):
    with pytest.raises(ValueError):
        memory_repository.save("name", "   ")


def test_save_rejects_empty_category(memory_repository):
    with pytest.raises(ValueError):
        memory_repository.save(
            "name",
            "Jeel",
            category=" ",
        )


def test_search_rejects_empty_query(memory_repository):
    with pytest.raises(ValueError):
        memory_repository.search("")


def test_memory_survives_database_restart(tmp_path):
    database_url = (
        f"sqlite:///{(tmp_path / 'persistent_memory.db').as_posix()}"
    )

    # First database session
    database1 = Database(database_url)
    database1.initialize()

    repository1 = UserMemoryRepository(database1)

    repository1.save(
        "name",
        "My name is Jeel",
    )

    database1.close()

    # Simulate FRIDAY restarting
    database2 = Database(database_url)
    database2.initialize()

    repository2 = UserMemoryRepository(database2)

    try:
        memory = repository2.get("name")

        assert memory is not None
        assert memory.content == "My name is Jeel"

    finally:
        database2.close()
