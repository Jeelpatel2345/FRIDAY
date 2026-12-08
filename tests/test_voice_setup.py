
import pytest

from app.voice.factory import VoiceProviderFactory
from app.voice.pyttsx3_provider import Pyttsx3Provider
from app.voice.setup import create_voice_provider_factory
from app.voice.vosk_provider import VoskSpeechRecognitionProvider

from pathlib import Path

from app.core.config import AppConfig
from app.voice.setup import (
    ConfiguredVoiceProviders,
    create_configured_voice_providers,
)

class FakeSpeechEngine:

    def __init__(self):
        self.properties = {}

    def setProperty(self, name, value):
        self.properties[name] = value

    def say(self, text):
        pass

    def runAndWait(self):
        pass

    def stop(self):
        pass

def test_configured_voice_providers_are_created_when_enabled():
    config = AppConfig(VOICE_ENABLED=True)

    providers = create_configured_voice_providers(config)

    assert isinstance(providers, ConfiguredVoiceProviders)


def test_configured_voice_providers_are_disabled_by_default():
    config = AppConfig(_env_file=None)

    providers = create_configured_voice_providers(config)

    assert providers is None

def test_configured_providers_use_configured_model_path():
    config = AppConfig(
        VOICE_ENABLED=True,
        VOICE_MODEL_PATH="custom/models/vosk",
    )

    providers = create_configured_voice_providers(config)

    assert providers is not None
    assert providers.config.VOICE_MODEL_PATH == Path(
        "custom/models/vosk"
    )


def test_configured_setup_does_not_initialize_voice_hardware():
    config = AppConfig(VOICE_ENABLED=True)

    providers = create_configured_voice_providers(config)

    assert providers is not None
    assert isinstance(providers.factory, VoiceProviderFactory)


def test_configured_setup_rejects_invalid_config():
    with pytest.raises(TypeError, match="AppConfig"):
        create_configured_voice_providers(None)


def test_configured_setup_rejects_invalid_factory():
    config = AppConfig(VOICE_ENABLED=True)

    with pytest.raises(TypeError, match="VoiceProviderFactory"):
        create_configured_voice_providers(
            config,
            factory=object(),
        )
        
class FakeRecognizer:

    def __init__(self, model, sample_rate):
        self.model = model
        self.sample_rate = sample_rate

    def AcceptWaveform(self, audio_data):
        return True

    def FinalResult(self):
        return '{"text": "hello friday"}'


def test_setup_returns_voice_provider_factory():
    factory = create_voice_provider_factory()

    assert isinstance(factory, VoiceProviderFactory)


def test_vosk_provider_is_registered():
    factory = create_voice_provider_factory()

    provider = factory.create_recognition_provider(
        "vosk",
        model_path="fake-model",
        model=object(),
        recognizer_factory=FakeRecognizer,
    )

    assert isinstance(provider, VoskSpeechRecognitionProvider)


def test_pyttsx3_provider_is_registered():
    factory = create_voice_provider_factory()

    provider = factory.create_synthesis_provider(
        "pyttsx3",
        engine=FakeSpeechEngine(),
    )

    assert isinstance(provider, Pyttsx3Provider)


def test_recognition_and_synthesis_are_independent():
    factory = create_voice_provider_factory()

    recognition = factory.create_recognition_provider(
        "vosk",
        model_path="fake-model",
        model=object(),
        recognizer_factory=FakeRecognizer,
    )

    synthesis = factory.create_synthesis_provider(
        "pyttsx3",
        engine=FakeSpeechEngine(),
    )

    assert isinstance(recognition, VoskSpeechRecognitionProvider)
    assert isinstance(synthesis, Pyttsx3Provider)


def test_unknown_provider_is_not_automatically_registered():
    factory = create_voice_provider_factory()

    with pytest.raises(ValueError, match="Unsupported recognition"):
        factory.create_recognition_provider("unknown")

    with pytest.raises(ValueError, match="Unsupported synthesis"):
        factory.create_synthesis_provider("unknown")
