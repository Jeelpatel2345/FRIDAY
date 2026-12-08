
import pytest

from app.voice.base import (
    SpeechRecognitionProvider,
    SpeechSynthesisProvider,
)
from app.voice.factory import VoiceProviderFactory


class DummyRecognitionProvider(SpeechRecognitionProvider):

    def __init__(self, language="en-IN"):
        self.language = language

    def transcribe(self, audio_data: bytes, sample_rate: int) -> str:
        return "hello friday"


class DummySynthesisProvider(SpeechSynthesisProvider):

    def __init__(self, voice="default"):
        self.voice = voice

    def speak(self, text: str) -> None:
        self.last_text = text

    def stop(self) -> None:
        self.stopped = True


class InvalidProvider:
    pass


def test_register_and_create_recognition_provider():

    factory = VoiceProviderFactory()

    factory.register_recognition_provider(
        "dummy",
        DummyRecognitionProvider,
    )

    provider = factory.create_recognition_provider(
        "dummy",
        language="en-IN",
    )

    assert isinstance(provider, DummyRecognitionProvider)
    assert provider.language == "en-IN"


def test_register_and_create_synthesis_provider():

    factory = VoiceProviderFactory()

    factory.register_synthesis_provider(
        "dummy",
        DummySynthesisProvider,
    )

    provider = factory.create_synthesis_provider(
        "dummy",
        voice="test-voice",
    )

    assert isinstance(provider, DummySynthesisProvider)
    assert provider.voice == "test-voice"


def test_provider_names_are_normalized():

    factory = VoiceProviderFactory()

    factory.register_recognition_provider(
        "  DUMMY  ",
        DummyRecognitionProvider,
    )

    provider = factory.create_recognition_provider("dummy")

    assert isinstance(provider, DummyRecognitionProvider)


@pytest.mark.parametrize("name", ["", "   ", None, 123])
def test_empty_or_invalid_provider_name_is_rejected(name):

    factory = VoiceProviderFactory()

    with pytest.raises(ValueError):
        factory.create_recognition_provider(name)


def test_unknown_recognition_provider_is_rejected():

    factory = VoiceProviderFactory()

    with pytest.raises(ValueError, match="Unsupported recognition"):
        factory.create_recognition_provider("unknown")


def test_unknown_synthesis_provider_is_rejected():

    factory = VoiceProviderFactory()

    with pytest.raises(ValueError, match="Unsupported synthesis"):
        factory.create_synthesis_provider("unknown")


def test_duplicate_recognition_provider_is_rejected():

    factory = VoiceProviderFactory()

    factory.register_recognition_provider(
        "dummy",
        DummyRecognitionProvider,
    )

    with pytest.raises(ValueError, match="already registered"):
        factory.register_recognition_provider(
            "dummy",
            DummyRecognitionProvider,
        )


def test_duplicate_synthesis_provider_is_rejected():

    factory = VoiceProviderFactory()

    factory.register_synthesis_provider(
        "dummy",
        DummySynthesisProvider,
    )

    with pytest.raises(ValueError, match="already registered"):
        factory.register_synthesis_provider(
            "dummy",
            DummySynthesisProvider,
        )


def test_invalid_recognition_provider_class_is_rejected():

    factory = VoiceProviderFactory()

    with pytest.raises(TypeError):
        factory.register_recognition_provider(
            "invalid",
            InvalidProvider,
        )


def test_invalid_synthesis_provider_class_is_rejected():

    factory = VoiceProviderFactory()

    with pytest.raises(TypeError):
        factory.register_synthesis_provider(
            "invalid",
            InvalidProvider,
        )


def test_recognition_and_synthesis_registries_are_independent():

    factory = VoiceProviderFactory()

    factory.register_recognition_provider(
        "dummy",
        DummyRecognitionProvider,
    )

    factory.register_synthesis_provider(
        "dummy",
        DummySynthesisProvider,
    )

    recognition = factory.create_recognition_provider("dummy")
    synthesis = factory.create_synthesis_provider("dummy")

    assert isinstance(recognition, DummyRecognitionProvider)
    assert isinstance(synthesis, DummySynthesisProvider)
