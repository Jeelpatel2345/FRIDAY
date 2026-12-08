from dataclasses import dataclass
from pathlib import Path

from app.core.config import AppConfig
from app.voice.base import (
    SpeechRecognitionProvider,
    SpeechSynthesisProvider,
)
from app.voice.factory import VoiceProviderFactory
from app.voice.pyttsx3_provider import Pyttsx3Provider
from app.voice.vosk_provider import VoskSpeechRecognitionProvider


@dataclass(frozen=True)
class ConfiguredVoiceProviders:
    """Hold configured voice providers without initializing them."""

    config: AppConfig
    factory: VoiceProviderFactory

    def create_recognition_provider(
        self,
    ) -> SpeechRecognitionProvider:
        """Create the configured speech recognition provider."""

        return self.factory.create_recognition_provider(
            self.config.VOICE_RECOGNITION_PROVIDER,
            model_path=str(Path(self.config.VOICE_MODEL_PATH)),
        )

    def create_synthesis_provider(
        self,
    ) -> SpeechSynthesisProvider:
        """Create the configured speech synthesis provider."""

        kwargs: dict = {}
        if self.config.VOICE_SYNTHESIS_PROVIDER == "pyttsx3":
            kwargs = {
                "rate": self.config.VOICE_RATE,
                "volume": self.config.VOICE_VOLUME,
                "voice_id": self.config.VOICE_ID,
                "gender_preference": self.config.VOICE_GENDER_PREFERENCE,
                "language": self.config.VOICE_LANGUAGE,
            }

        return self.factory.create_synthesis_provider(
            self.config.VOICE_SYNTHESIS_PROVIDER,
            **kwargs,
        )


def create_voice_provider_factory() -> VoiceProviderFactory:
    """Create a factory with FRIDAY's built-in voice providers."""

    factory = VoiceProviderFactory()

    factory.register_recognition_provider(
        "vosk",
        VoskSpeechRecognitionProvider,
    )

    factory.register_synthesis_provider(
        "pyttsx3",
        Pyttsx3Provider,
    )

    return factory


def create_configured_voice_providers(
    config: AppConfig,
    factory: VoiceProviderFactory | None = None,
) -> ConfiguredVoiceProviders | None:
    """Prepare configured voice providers without loading audio hardware."""

    if not isinstance(config, AppConfig):
        raise TypeError("config must be an AppConfig instance.")

    if not config.VOICE_ENABLED:
        return None

    if factory is None:
        factory = create_voice_provider_factory()

    if not isinstance(factory, VoiceProviderFactory):
        raise TypeError(
            "factory must be a VoiceProviderFactory instance."
        )

    return ConfiguredVoiceProviders(
        config=config,
        factory=factory,
    )
