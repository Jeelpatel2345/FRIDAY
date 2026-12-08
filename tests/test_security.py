
from pathlib import Path

import pytest
from pydantic import SecretStr

from app.core.config import AppConfig
from app.core.error_handle import handle_exception
from app.core.paths import PROJECT_ROOT


def test_environment_configuration():
    config = AppConfig(
        _env_file=None,
        APP_NAME="FRIDAY",
        APP_ENV="development",
    )

    assert config.APP_NAME == "FRIDAY"
    assert config.APP_ENV == "development"


def test_api_key_is_secret():
    config = AppConfig(
        _env_file=None,
        AI_API_KEY="test-secret-key",
    )

    assert isinstance(config.AI_API_KEY, SecretStr)
    assert "test-secret-key" not in str(config.AI_API_KEY)


def test_error_handler_returns_safe_message():
    secret_error = RuntimeError("Internal test error")

    message = handle_exception(
        secret_error,
        "Test operation",
    )

    assert "Test operation" in message
    assert "Internal test error" not in message


def test_error_handler_does_not_expose_traceback():
    message = handle_exception(
        ValueError("Sensitive internal detail"),
        "Configuration",
    )

    assert "Traceback" not in message
    assert "Sensitive internal detail" not in message


def test_environment_values_are_normalized():
    config = AppConfig(
        _env_file=None,
        APP_ENV=" development ",
        LOG_LEVEL=" debug ",
    )

    assert config.APP_ENV == "development"
    assert config.LOG_LEVEL == "DEBUG"


def test_system_environment_overrides_dotenv(
    tmp_path,
    monkeypatch,
):
    env_file = tmp_path / ".env"

    env_file.write_text(
        "APP_NAME=DotEnvName\n"
        "APP_ENV=testing\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("APP_NAME", "SystemEnvironmentName")

    config = AppConfig(_env_file=env_file)

    assert config.APP_NAME == "SystemEnvironmentName"
    assert config.APP_ENV == "testing"


def test_relative_database_path_uses_project_root():
    config = AppConfig(
        _env_file=None,
        DATABASE_URL="sqlite:///data/custom.db",
    )

    expected_path = (
        PROJECT_ROOT / "data" / "custom.db"
    ).resolve()

    assert config.DATABASE_URL == (
        f"sqlite:///{expected_path.as_posix()}"
    )


def test_absolute_database_path_remains_absolute(tmp_path):
    database_path = tmp_path / "custom.db"

    config = AppConfig(
        _env_file=None,
        DATABASE_URL=f"sqlite:///{database_path.as_posix()}",
    )

    assert config.DATABASE_URL == (
        f"sqlite:///{database_path.as_posix()}"
    )


def test_memory_database_is_preserved():
    config = AppConfig(
        _env_file=None,
        DATABASE_URL="sqlite:///:memory:",
    )

    assert config.DATABASE_URL == "sqlite:///:memory:"


def test_empty_log_level_is_rejected():
    with pytest.raises(ValueError):
        AppConfig(
            _env_file=None,
            LOG_LEVEL=" ",
        )


def test_empty_database_url_is_rejected():
    with pytest.raises(ValueError):
        AppConfig(
            _env_file=None,
            DATABASE_URL=" ",
        )


def test_env_file_uses_project_root():
    configured_env_file = AppConfig.model_config["env_file"]

    assert Path(configured_env_file) == PROJECT_ROOT / ".env"
