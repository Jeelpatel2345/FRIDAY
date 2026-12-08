
import pytest

from app.memory.database import Database


def create_test_database(tmp_path):
    database_url = (
        f"sqlite:///{(tmp_path / 'friday_test.db').as_posix()}"
    )

    database = Database(database_url)
    database.initialize()

    return database


def test_database_initialization(tmp_path):
    database = create_test_database(tmp_path)

    assert database.health_check() is True

    database.close()


def test_database_session(tmp_path):
    database = create_test_database(tmp_path)

    with database.session() as session:
        from sqlalchemy import text

        result = session.execute(text("SELECT 1")).scalar()

        assert result == 1

    database.close()


def test_database_uninitialized():
    database = Database("sqlite:///:memory:")

    assert database.health_check() is False

    with pytest.raises(RuntimeError):
        with database.session():
            pass

    database.close()


def test_database_close(tmp_path):
    database = create_test_database(tmp_path)

    database.close()

    assert database.health_check() is False
