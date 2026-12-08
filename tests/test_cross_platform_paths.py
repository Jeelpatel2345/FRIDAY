
from pathlib import Path
import app.core.paths as paths_module

from app.core.paths import PROJECT_ROOT, resolve_project_path
from app.memory.database import Database


def test_project_root_is_absolute():
    assert PROJECT_ROOT.is_absolute()


def test_relative_path_uses_project_root():
    result = resolve_project_path("data/friday.db")
    assert result.is_absolute()
    assert result == (PROJECT_ROOT / "data/friday.db").resolve()


def test_absolute_path_remains_absolute(tmp_path):
    result = resolve_project_path(tmp_path / "test.txt")
    assert result == tmp_path / "test.txt"


def test_database_uses_absolute_path():
    database = Database("sqlite:///data/friday.db")
    try:
        assert Path(database.engine.url.database).is_absolute()
    finally:
        database.close()


def test_custom_data_directory(monkeypatch, tmp_path):
    custom_dir = tmp_path / "custom_data"

    monkeypatch.setenv("FRIDAY_DATA_DIR", str(custom_dir))
    monkeypatch.setenv("APP_ENV", "production")

    result = paths_module.get_data_directory()

    assert result == custom_dir.resolve()


def test_production_data_directory(monkeypatch, tmp_path):
    expected = tmp_path / "friday_data"

    monkeypatch.delenv("FRIDAY_DATA_DIR", raising=False)
    monkeypatch.setenv("APP_ENV", "production")

    monkeypatch.setattr(
        paths_module,
        "user_data_path",
        lambda **kwargs: expected,
    )

    result = paths_module.get_data_directory()

    assert result == expected


def test_custom_logs_directory(monkeypatch, tmp_path):
    custom_dir = tmp_path / "custom_logs"

    monkeypatch.setenv("FRIDAY_LOG_DIR", str(custom_dir))
    monkeypatch.setenv("APP_ENV", "production")

    result = paths_module.get_logs_directory()

    assert result == custom_dir.resolve()


def test_production_logs_directory(monkeypatch, tmp_path):
    expected = tmp_path / "friday_logs"

    monkeypatch.delenv("FRIDAY_LOG_DIR", raising=False)
    monkeypatch.setenv("APP_ENV", "production")

    monkeypatch.setattr(
        paths_module,
        "user_log_path",
        lambda **kwargs: expected,
    )

    result = paths_module.get_logs_directory()

    assert result == expected


def test_memory_database_remains_supported():
    database = Database("sqlite:///:memory:")
    try:
        assert database.engine.url.database == ":memory:"
    finally:
        database.close()


def test_database_creates_parent_directory(tmp_path):
    database_file = tmp_path / "nested" / "friday.db"
    database = Database(f"sqlite:///{database_file.as_posix()}")
    try:
        assert database_file.parent.exists()
        assert Path(database.engine.url.database) == database_file
    finally:
        database.close()
