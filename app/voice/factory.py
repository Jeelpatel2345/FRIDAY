
from typing import Any

from app.voice.base import (
    SpeechRecognitionProvider,
    SpeechSynthesisProvider,
)


class VoiceProviderFactory:
    """Factory for creating FRIDAY voice providers."""

    def __init__(self) -> None:
        self._recognition_providers: dict[str, type] = {}
        self._synthesis_providers: dict[str, type] = {}

    @staticmethod
    def _validate_provider_name(provider_name: str) -> str:
        if (
            not isinstance(provider_name, str)
            or not provider_name.strip()
        ):
            raise ValueError("Voice provider name is required.")

        return provider_name.strip().lower()

    def register_recognition_provider(
        self,
        provider_name: str,
        provider_class: type[SpeechRecognitionProvider],
    ) -> None:
        name = self._validate_provider_name(provider_name)

        if (
            not isinstance(provider_class, type)
            or not issubclass(provider_class, SpeechRecognitionProvider)
        ):
            raise TypeError(
                "Recognition provider must inherit "
                "SpeechRecognitionProvider."
            )

        if name in self._recognition_providers:
            raise ValueError(
                f"Recognition provider already registered: {name}"
            )

        self._recognition_providers[name] = provider_class

    def register_synthesis_provider(
        self,
        provider_name: str,
        provider_class: type[SpeechSynthesisProvider],
    ) -> None:
        name = self._validate_provider_name(provider_name)

        if (
            not isinstance(provider_class, type)
            or not issubclass(provider_class, SpeechSynthesisProvider)
        ):
            raise TypeError(
                "Synthesis provider must inherit "
                "SpeechSynthesisProvider."
            )

        if name in self._synthesis_providers:
            raise ValueError(
                f"Synthesis provider already registered: {name}"
            )

        self._synthesis_providers[name] = provider_class

    def create_recognition_provider(
        self,
        provider_name: str,
        **kwargs: Any,
    ) -> SpeechRecognitionProvider:
        name = self._validate_provider_name(provider_name)

        provider_class = self._recognition_providers.get(name)

        if provider_class is None:
            supported = ", ".join(
                sorted(self._recognition_providers)
            ) or "none"

            raise ValueError(
                f"Unsupported recognition provider '{name}'. "
                f"Registered providers: {supported}"
            )

        return provider_class(**kwargs)

    def create_synthesis_provider(
        self,
        provider_name: str,
        **kwargs: Any,
    ) -> SpeechSynthesisProvider:
        name = self._validate_provider_name(provider_name)

        provider_class = self._synthesis_providers.get(name)

        if provider_class is None:
            supported = ", ".join(
                sorted(self._synthesis_providers)
            ) or "none"

            raise ValueError(
                f"Unsupported synthesis provider '{name}'. "
                f"Registered providers: {supported}"
            )

        return provider_class(**kwargs)
