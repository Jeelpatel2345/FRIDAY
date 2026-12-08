
import pytest
from pydantic import SecretStr

from app.ai.manager import initialize_ai_provider
from app.ai.providers import OpenAIProvider
from app.core.config import AppConfig


def test_ai_disabled_returns_none():
    config = AppConfig(
        _env_file=None,
        AI_PROVIDER="none",
    )

    assert initialize_ai_provider(config) is None


def test_missing_api_key_returns_none():
    config = AppConfig(
        _env_file=None,
        AI_PROVIDER="openai",
        AI_API_KEY=None,
    )

    assert initialize_ai_provider(config) is None


def test_openai_provider_initializes():
    config = AppConfig(
        _env_file=None,
        AI_PROVIDER="openai",
        AI_MODEL="gpt-4.1-mini",
        AI_API_KEY=SecretStr("test-api-key"),
    )

    provider = initialize_ai_provider(config)

    assert isinstance(provider, OpenAIProvider)
    assert provider.model == "gpt-4.1-mini"


def test_unsupported_provider_is_rejected():
    config = AppConfig(
        _env_file=None,
        AI_PROVIDER="unsupported",
        AI_API_KEY="test-api-key",
    )

    with pytest.raises(ValueError, match="Unsupported AI provider"):
        initialize_ai_provider(config)


def test_provider_initialization_does_not_require_network():
    config = AppConfig(
        _env_file=None,
        AI_PROVIDER="openai",
        AI_API_KEY="test-api-key",
    )

    provider = initialize_ai_provider(config)

    assert provider is not None
