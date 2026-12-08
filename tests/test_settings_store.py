
from app.memory.database import Database
from app.memory.settings_store import SettingsStore


def create_settings_store(tmp_path):
    database_url = (
        f"sqlite:///{(tmp_path / 'settings_test.db').as_posix()}"
    )

    database = Database(database_url)
    database.initialize()

    return database, SettingsStore(database)

def test_settings_survive_database_restart(tmp_path):

    database_url = (
        f"sqlite:///{(tmp_path / 'persistent_test.db').as_posix()}"
    )

    # First application session
    database1 = Database(database_url)
    database1.initialize()

    store1 = SettingsStore(database1)
    store1.set("assistant_name", "FRIDAY")

    database1.close()

    # Simulate application restart
    database2 = Database(database_url)
    database2.initialize()

    store2 = SettingsStore(database2)

    assert store2.get("assistant_name") == "FRIDAY"

    database2.close()


def test_save_and_get_setting(tmp_path):
    database, store = create_settings_store(tmp_path)

    store.set("theme", "dark")

    assert store.get("theme") == "dark"

    database.close()


def test_default_setting(tmp_path):
    database, store = create_settings_store(tmp_path)

    assert store.get("unknown_setting", "default") == "default"

    database.close()


def test_update_existing_setting(tmp_path):
    database, store = create_settings_store(tmp_path)

    store.set("theme", "dark")
    store.set("theme", "light")

    assert store.get("theme") == "light"

    database.close()


def test_delete_setting(tmp_path):
    database, store = create_settings_store(tmp_path)

    store.set("theme", "dark")

    assert store.delete("theme") is True
    assert store.get("theme") is None

    database.close()


def test_get_all_settings(tmp_path):
    database, store = create_settings_store(tmp_path)

    store.set("theme", "dark")
    store.set("voice_enabled", True)

    result = store.get_all()

    assert result["theme"] == "dark"
    assert result["voice_enabled"] is True

    database.close()


def test_empty_setting_key(tmp_path):
    database, store = create_settings_store(tmp_path)

    import pytest

    with pytest.raises(ValueError):
        store.set("", "dark")

    database.close()
