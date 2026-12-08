
from app.ai.providers.base import AIProvider
from app.ai.providers.openai_provider import OpenAIProvider
from app.ai.providers.ollama_provider import OllamaProvider


SUPPORTED_PROVIDERS = {
    "openai": OpenAIProvider,
    "ollama": OllamaProvider,
}


def create_ai_provider(
    provider_name: str,
    api_key: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> AIProvider:
    """Create an AI provider using the configured provider name."""

    if not isinstance(provider_name, str) or not provider_name.strip():
        raise ValueError("AI provider name is required.")

    normalized_name = provider_name.strip().lower()

    provider_class = SUPPORTED_PROVIDERS.get(normalized_name)

    if provider_class is None:
        supported = ", ".join(sorted(SUPPORTED_PROVIDERS))
        raise ValueError(
            f"Unsupported AI provider '{normalized_name}'. "
            f"Supported providers: {supported}"
        )

    if normalized_name == "openai":
        if not api_key:
            raise ValueError("OpenAI API key is required.")

        return OpenAIProvider(
            api_key=api_key,
            model=model or "gpt-4.1-mini",
        )

    if normalized_name == "ollama":
        return OllamaProvider(
            model=model or "qwen2.5:3b",
            base_url=base_url or "http://localhost:11434",
        )

    raise ValueError("Unable to initialize AI provider.")
