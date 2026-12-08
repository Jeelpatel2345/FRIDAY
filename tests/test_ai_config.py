
import pytest
from pydantic import SecretStr

from app.core.config import AppConfig


from pathlib import Path

from app.core.config import PROJECT_ROOT


def test_app_name_cannot_be_empty():
    with pytest.raises(ValueError, match="APP_NAME cannot be empty"):
        AppConfig(_env_file=None, APP_NAME="   ")


def test_app_environment_cannot_be_empty():
    with pytest.raises(ValueError, match="Configuration value cannot be empty"):
        AppConfig(_env_file=None, APP_ENV="   ")


def test_ai_provider_cannot_be_empty():
    with pytest.raises(ValueError, match="Configuration value cannot be empty"):
        AppConfig(_env_file=None, AI_PROVIDER="   ")


def test_ai_base_url_cannot_be_empty():
    with pytest.raises(ValueError, match="AI_BASE_URL cannot be empty"):
        AppConfig(_env_file=None, AI_BASE_URL="   ")


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com",
        "localhost:11434",
        "http://",
        "https:///missing-host",
    ],
)
def test_ai_base_url_rejects_invalid_urls(url):
    with pytest.raises(
        ValueError,
        match="AI_BASE_URL must be a valid HTTP or HTTPS URL",
    ):
        AppConfig(_env_file=None, AI_BASE_URL=url)


def test_log_level_cannot_be_empty():
    with pytest.raises(ValueError, match="LOG_LEVEL cannot be empty"):
        AppConfig(_env_file=None, LOG_LEVEL="   ")


def test_log_level_rejects_invalid_value():
    with pytest.raises(ValueError, match="Invalid LOG_LEVEL"):
        AppConfig(_env_file=None, LOG_LEVEL="INVALID_LEVEL")


def test_database_url_cannot_be_empty():
    with pytest.raises(ValueError, match="DATABASE_URL cannot be empty"):
        AppConfig(_env_file=None, DATABASE_URL="   ")


def test_non_sqlite_database_url_is_preserved():
    database_url = "postgresql://user:password@localhost/friday"

    config = AppConfig(
        _env_file=None,
        DATABASE_URL=database_url,
    )

    assert config.DATABASE_URL == database_url


def test_sqlite_memory_database_url_is_preserved():
    config = AppConfig(
        _env_file=None,
        DATABASE_URL="sqlite:///:memory:",
    )

    assert config.DATABASE_URL == "sqlite:///:memory:"


def test_relative_sqlite_database_path_is_resolved():
    config = AppConfig(
        _env_file=None,
        DATABASE_URL="sqlite:///data/test.db",
    )

    expected_path = (PROJECT_ROOT / "data" / "test.db").resolve()

    assert config.DATABASE_URL == (
        f"sqlite:///{expected_path.as_posix()}"
    )


def test_voice_recognition_provider_cannot_be_empty():
    with pytest.raises(ValueError, match="Voice provider cannot be empty"):
        AppConfig(
            _env_file=None,
            VOICE_RECOGNITION_PROVIDER="   ",
        )


def test_voice_synthesis_provider_cannot_be_empty():
    with pytest.raises(ValueError, match="Voice provider cannot be empty"):
        AppConfig(
            _env_file=None,
            VOICE_SYNTHESIS_PROVIDER="   ",
        )


def test_voice_language_cannot_be_empty():
    with pytest.raises(ValueError, match="VOICE_LANGUAGE cannot be empty"):
        AppConfig(_env_file=None, VOICE_LANGUAGE="   ")


def test_voice_sample_rate_rejects_boolean():
    with pytest.raises(
        ValueError,
        match="VOICE_SAMPLE_RATE must be an integer, not a boolean",
    ):
        AppConfig(_env_file=None, VOICE_SAMPLE_RATE=True)


@pytest.mark.parametrize("sample_rate", [0, -1])
def test_voice_sample_rate_must_be_positive(sample_rate):
    with pytest.raises(
        ValueError,
        match="VOICE_SAMPLE_RATE must be a positive integer",
    ):
        AppConfig(
            _env_file=None,
            VOICE_SAMPLE_RATE=sample_rate,
        )


def test_voice_model_path_cannot_be_empty():
    with pytest.raises(ValueError, match="VOICE_MODEL_PATH cannot be empty"):
        AppConfig(_env_file=None, VOICE_MODEL_PATH="   ")


def test_voice_id_is_trimmed():
    config = AppConfig(
        _env_file=None,
        VOICE_ID="  voice-123  ",
    )

    assert config.VOICE_ID == "voice-123"


def test_empty_voice_id_becomes_none():
    config = AppConfig(
        _env_file=None,
        VOICE_ID="   ",
    )

    assert config.VOICE_ID is None


def test_voice_rate_rejects_boolean():
    with pytest.raises(
        ValueError,
        match="VOICE_RATE must be an integer, not a boolean",
    ):
        AppConfig(_env_file=None, VOICE_RATE=True)


@pytest.mark.parametrize("rate", [0, -1])
def test_voice_rate_must_be_positive(rate):
    with pytest.raises(
        ValueError,
        match="VOICE_RATE must be a positive integer",
    ):
        AppConfig(_env_file=None, VOICE_RATE=rate)


@pytest.mark.parametrize("volume", [-0.1, 1.1])
def test_voice_volume_must_be_between_zero_and_one(volume):
    with pytest.raises(
        ValueError,
        match="VOICE_VOLUME must be between 0.0 and 1.0",
    ):
        AppConfig(_env_file=None, VOICE_VOLUME=volume)

def test_ai_defaults_are_optional():
    config = AppConfig(_env_file=None)

    assert config.AI_PROVIDER == "none"
    assert config.AI_MODEL == "gpt-4.1-mini"
    assert config.AI_API_KEY is None


def test_ai_provider_is_normalized():
    config = AppConfig(
        _env_file=None,
        AI_PROVIDER=" OPENAI ",
    )

    assert config.AI_PROVIDER == "openai"


def test_ai_model_is_trimmed():
    config = AppConfig(
        _env_file=None,
        AI_MODEL="  gpt-4.1-mini  ",
    )

    assert config.AI_MODEL == "gpt-4.1-mini"


def test_ai_model_cannot_be_empty():
    with pytest.raises(ValueError, match="AI_MODEL cannot be empty"):
        AppConfig(
            _env_file=None,
            AI_MODEL=" ",
        )


def test_ai_api_key_is_stored_as_secret():
    config = AppConfig(
        _env_file=None,
        AI_API_KEY="test-secret-key",
    )

    assert isinstance(config.AI_API_KEY, SecretStr)
    assert config.AI_API_KEY.get_secret_value() == "test-secret-key"
    assert "test-secret-key" not in str(config.AI_API_KEY)


def test_empty_ai_api_key_becomes_none():
    config = AppConfig(
        _env_file=None,
        AI_API_KEY=" ",
    )

    assert config.AI_API_KEY is None
