
import logging
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.paths import PROJECT_ROOT, get_data_directory


def redact_url_credentials(url: str) -> str:
    """Mask any embedded username or password in a URL for safe display/logging."""

    if not isinstance(url, str) or not url.strip():
        return ""

    parsed = urlsplit(url.strip())
    if not parsed.username and not parsed.password:
        return url.strip()

    host_part = parsed.hostname or ""
    if parsed.port is not None:
        host_part = f"{host_part}:{parsed.port}"

    netloc = f"***:***@{host_part}" if host_part else "***:***"
    return parsed._replace(netloc=netloc).geturl()


def default_database_url() -> str:
    """Return the default SQLite database URL."""
    database_path = get_data_directory() / "friday.db"
    return f"sqlite:///{database_path.as_posix()}"


def default_voice_model_path() -> Path:
    """Return the default location of the Vosk speech model."""
    return (
        get_data_directory()
        / "models"
        / "vosk-model-small-en-in-0.4"
    )


class AppConfig(BaseSettings):
    """Centralized and validated FRIDAY application configuration."""

    # Application
    APP_NAME: str = "FRIDAY"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str = Field(default_factory=default_database_url)

    # AI provider
    AI_PROVIDER: str = "none"
    AI_MODEL: str = "gpt-4.1-mini"
    AI_API_KEY: SecretStr | None = None
    AI_BASE_URL: str = "http://localhost:11434"

    # Voice configuration
    VOICE_ENABLED: bool = False
    VOICE_RECOGNITION_PROVIDER: str = "vosk"
    VOICE_SYNTHESIS_PROVIDER: str = "pyttsx3"
    VOICE_LANGUAGE: str = "en-IN"
    VOICE_SAMPLE_RATE: int = 16000
    VOICE_MODEL_PATH: Path = Field(
        default_factory=default_voice_model_path
    )
    VOICE_ID: str | None = None
    VOICE_GENDER_PREFERENCE: str = "female"
    VOICE_RATE: int = 175
    VOICE_VOLUME: float = 1.0
    VOICE_SILENCE_THRESHOLD: float = 0.015
    VOICE_SILENCE_DURATION: float = 1.2
    VOICE_MAX_LISTEN_SECONDS: float = 15.0

    @field_validator("APP_NAME")
    @classmethod
    def validate_app_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("APP_NAME cannot be empty.")

        return value

    @field_validator("APP_ENV", "AI_PROVIDER")
    @classmethod
    def normalize_text_fields(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Configuration value cannot be empty.")

        return value.lower()

    @field_validator("AI_MODEL")
    @classmethod
    def validate_ai_model(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("AI_MODEL cannot be empty.")

        return value

    @field_validator("AI_BASE_URL")
    @classmethod
    def validate_ai_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")

        if not value:
            raise ValueError("AI_BASE_URL cannot be empty.")

        parsed_url = urlsplit(value)

        if (
            parsed_url.scheme not in {"http", "https"}
            or not parsed_url.netloc
        ):
            raise ValueError(
                "AI_BASE_URL must be a valid HTTP or HTTPS URL."
            )

        return value

    @field_validator("AI_API_KEY", mode="before")
    @classmethod
    def normalize_api_key(cls, value):
        if isinstance(value, str):
            value = value.strip()

            if not value:
                return None

        return value

    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        value = value.strip().upper()

        if not value:
            raise ValueError("LOG_LEVEL cannot be empty.")

        if not isinstance(logging.getLevelName(value), int):
            raise ValueError(f"Invalid LOG_LEVEL: {value}")

        return value

    @field_validator("DATABASE_URL")
    @classmethod
    def resolve_database_path(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("DATABASE_URL cannot be empty.")

        if not value.startswith("sqlite:///"):
            return value

        database_path = value.removeprefix("sqlite:///")

        if database_path == ":memory:":
            return value

        path = Path(database_path).expanduser()

        if not path.is_absolute():
            path = PROJECT_ROOT / path

        resolved_path = path.resolve()

        return f"sqlite:///{resolved_path.as_posix()}"

    @field_validator(
        "VOICE_RECOGNITION_PROVIDER",
        "VOICE_SYNTHESIS_PROVIDER",
    )
    @classmethod
    def validate_voice_providers(cls, value: str) -> str:
        value = value.strip().lower()

        if not value:
            raise ValueError("Voice provider cannot be empty.")

        return value

    @field_validator("VOICE_LANGUAGE")
    @classmethod
    def validate_voice_language(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("VOICE_LANGUAGE cannot be empty.")

        return value

    @field_validator("VOICE_SAMPLE_RATE", mode="before")
    @classmethod
    def reject_boolean_sample_rate(cls, value):
        if isinstance(value, bool):
            raise ValueError(
                "VOICE_SAMPLE_RATE must be an integer, not a boolean."
            )

        return value

    @field_validator("VOICE_SAMPLE_RATE")
    @classmethod
    def validate_voice_sample_rate(cls, value: int) -> int:
        if value <= 0:
            raise ValueError(
                "VOICE_SAMPLE_RATE must be a positive integer."
            )

        return value

    @field_validator("VOICE_MODEL_PATH", mode="before")
    @classmethod
    def validate_voice_model_path(cls, value) -> Path:
        if isinstance(value, str):
            value = value.strip()

            if not value:
                raise ValueError(
                    "VOICE_MODEL_PATH cannot be empty."
                )

        return Path(value).expanduser()

    @field_validator("VOICE_ID", mode="before")
    @classmethod
    def normalize_voice_id(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("VOICE_GENDER_PREFERENCE")
    @classmethod
    def validate_voice_gender(cls, value: str) -> str:
        value = value.strip().lower()
        return value or "female"

    @field_validator("VOICE_RATE", mode="before")
    @classmethod
    def reject_boolean_voice_rate(cls, value):
        if isinstance(value, bool):
            raise ValueError("VOICE_RATE must be an integer, not a boolean.")
        return value

    @field_validator("VOICE_RATE")
    @classmethod
    def validate_voice_rate(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("VOICE_RATE must be a positive integer.")
        return value

    @field_validator("VOICE_VOLUME")
    @classmethod
    def validate_voice_volume(cls, value: float) -> float:
        if not 0.0 <= value <= 1.0:
            raise ValueError("VOICE_VOLUME must be between 0.0 and 1.0.")
        return float(value)

    @model_validator(mode="after")
    def enforce_production_safety(self) -> "AppConfig":
        """Ensure debug mode is disabled in production environments."""

        if self.APP_ENV == "production" and self.APP_DEBUG:
            object.__setattr__(self, "APP_DEBUG", False)
        return self

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_ignore_empty=True,
    )


# Shared application configuration instance.
settings = AppConfig()
