
import pytest

from app.voice.base import (
    SpeechRecognitionProvider,
    SpeechSynthesisProvider,
)


class DummyRecognitionProvider(SpeechRecognitionProvider):

    def transcribe(self, audio_data: bytes, sample_rate: int) -> str:
        return "hello friday"


class DummySynthesisProvider(SpeechSynthesisProvider):

    def speak(self, text: str) -> None:
        self.last_text = text

    def stop(self) -> None:
        self.stopped = True


def test_recognition_provider_is_abstract():
    with pytest.raises(TypeError):
        SpeechRecognitionProvider()


def test_synthesis_provider_is_abstract():
    with pytest.raises(TypeError):
        SpeechSynthesisProvider()


def test_dummy_recognition_provider():
    provider = DummyRecognitionProvider()

    result = provider.transcribe(
        audio_data=b"sample audio",
        sample_rate=16000,
    )

    assert result == "hello friday"


def test_dummy_synthesis_provider_speaks():
    provider = DummySynthesisProvider()

    provider.speak("Hello, I am FRIDAY.")

    assert provider.last_text == "Hello, I am FRIDAY."


def test_recognition_abstract_method_raises_not_implemented():
    with pytest.raises(NotImplementedError):
        SpeechRecognitionProvider.transcribe(
            None,
            audio_data=b"sample audio",
            sample_rate=16000,
        )


def test_synthesis_abstract_speak_raises_not_implemented():
    with pytest.raises(NotImplementedError):
        SpeechSynthesisProvider.speak(None, "Hello FRIDAY")


def test_synthesis_abstract_stop_raises_not_implemented():
    with pytest.raises(NotImplementedError):
        SpeechSynthesisProvider.stop(None)


def test_synthesis_default_list_voices():
    provider = DummySynthesisProvider()
    assert SpeechSynthesisProvider.list_voices(provider) == []


def test_synthesis_default_configure():
    provider = DummySynthesisProvider()

    result = SpeechSynthesisProvider.configure(
        provider,
        rate=180,
        volume=0.8,
        voice_id="test-voice",
        language="en",
    )

    assert result is None


def test_dummy_synthesis_provider_stops():
    provider = DummySynthesisProvider()

    provider.stop()

    assert provider.stopped is True


def test_recognition_abstract_method_raises_not_implemented():
    provider = DummyRecognitionProvider()

    with pytest.raises(NotImplementedError):
        SpeechRecognitionProvider.transcribe(
            provider,
            audio_data=b"sample audio",
            sample_rate=16000,
        )


def test_synthesis_abstract_speak_raises_not_implemented():
    provider = DummySynthesisProvider()

    with pytest.raises(NotImplementedError):
        SpeechSynthesisProvider.speak(provider, "Hello FRIDAY")


def test_synthesis_abstract_stop_raises_not_implemented():
    provider = DummySynthesisProvider()

    with pytest.raises(NotImplementedError):
        SpeechSynthesisProvider.stop(provider)


def test_synthesis_default_list_voices():
    provider = DummySynthesisProvider()

    assert provider.list_voices() == []


def test_synthesis_default_configure():
    provider = DummySynthesisProvider()

    result = provider.configure(
        rate=180,
        volume=0.8,
        voice_id="test-voice",
        language="en",
    )

    assert result is None
