
import sqlite3

import pytest

from app.core.exceptions import DatabaseError
from app.memory.database import Database


def create_database(tmp_path):

    database_url = (
        f"sqlite:///{(tmp_path / 'friday.db').as_posix()}"
    )

    database = Database(database_url)
    database.initialize()

    return database


def test_database_backup_creation(tmp_path):

    database = create_database(tmp_path)

    backup_path = tmp_path / "backups" / "friday_backup.db"

    result = database.backup(str(backup_path))

    assert result.exists()
    assert result.stat().st_size > 0

    database.close()


def test_database_backup_contains_valid_database(tmp_path):

    database = create_database(tmp_path)

    backup_path = tmp_path / "backup.db"

    database.backup(str(backup_path))

    with sqlite3.connect(str(backup_path)) as connection:
        result = connection.execute("SELECT 1").fetchone()

    assert result == (1,)

    database.close()


def test_backup_requires_initialized_database():

    database = Database("sqlite:///data/test.db")

    with pytest.raises(DatabaseError):
        database.backup("backups/test.db")

    database.close()


def test_backup_rejects_memory_database():

    database = Database("sqlite:///:memory:")
    database.initialize()

    with pytest.raises(DatabaseError):
        database.backup("backups/test.db")

    database.close()
