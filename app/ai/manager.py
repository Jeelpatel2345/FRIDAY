
from app.ai.providers import AIProvider, create_ai_provider
from app.core.config import AppConfig, settings


def initialize_ai_provider(
    config: AppConfig = settings,
) -> AIProvider | None:
    """Initialize the configured AI provider."""

    provider_name = config.AI_PROVIDER.strip().lower()

    # AI is intentionally disabled.
    if provider_name == "none":
        return None

    # Initialize local Ollama provider.
    if provider_name == "ollama":
        return create_ai_provider(
            provider_name="ollama",
            model=config.AI_MODEL,
            base_url=config.AI_BASE_URL,
        )

    # Initialize OpenAI provider.
    if provider_name == "openai":
        if config.AI_API_KEY is None:
            return None

        api_key = config.AI_API_KEY.get_secret_value()

        if not api_key:
            return None

        return create_ai_provider(
            provider_name="openai",
            api_key=api_key,
            model=config.AI_MODEL,
        )

    # Reject unsupported providers.
    return create_ai_provider(
        provider_name=provider_name,
        model=config.AI_MODEL,
    )
