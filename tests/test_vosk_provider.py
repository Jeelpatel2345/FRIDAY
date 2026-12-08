
import json

import pytest

from app.voice.vosk_provider import VoskSpeechRecognitionProvider


class FakeRecognizer:

    def __init__(self, model, sample_rate):
        self.model = model
        self.sample_rate = sample_rate
        self.audio_data = None

    def AcceptWaveform(self, audio_data):
        self.audio_data = audio_data
        return True

    def FinalResult(self):
        return json.dumps({"text": "hello friday"})


class FakeRecognizerFactory:

    def __init__(self):
        self.instances = []

    def __call__(self, model, sample_rate):
        recognizer = FakeRecognizer(model, sample_rate)
        self.instances.append(recognizer)
        return recognizer


@pytest.fixture
def provider_components():
    model = object()
    factory = FakeRecognizerFactory()
    provider = VoskSpeechRecognitionProvider(
        model_path="fake-model",
        model=model,
        recognizer_factory=factory,
    )
    return provider, model, factory


def test_provider_initialization(provider_components):
    provider, model, factory = provider_components

    assert provider.model is model
    assert provider.recognizer_factory is factory
    assert str(provider.model_path) == "fake-model"


def test_transcribe_returns_recognized_text(provider_components):
    provider, _, _ = provider_components

    result = provider.transcribe(b"sample audio", 16000)

    assert result == "hello friday"


def test_transcribe_passes_audio_to_recognizer(provider_components):
    provider, model, factory = provider_components

    provider.transcribe(b"sample audio", 16000)

    recognizer = factory.instances[0]

    assert recognizer.model is model
    assert recognizer.sample_rate == 16000
    assert recognizer.audio_data == b"sample audio"


def test_transcribe_creates_new_recognizer_each_time(
    provider_components,
):
    provider, _, factory = provider_components

    provider.transcribe(b"first audio", 16000)
    provider.transcribe(b"second audio", 16000)

    assert len(factory.instances) == 2
    assert factory.instances[0] is not factory.instances[1]


def test_empty_model_path_is_rejected():
    with pytest.raises(ValueError):
        VoskSpeechRecognitionProvider(
            model_path="   ",
            model=object(),
            recognizer_factory=FakeRecognizerFactory(),
        )


@pytest.mark.parametrize("audio_data", [b"", None, "audio", 123])
def test_invalid_audio_data_is_rejected(provider_components, audio_data):
    provider, _, _ = provider_components

    with pytest.raises(ValueError):
        provider.transcribe(audio_data, 16000)


@pytest.mark.parametrize("sample_rate", [0, -1, True, 16000.5])
def test_invalid_sample_rate_is_rejected(
    provider_components,
    sample_rate,
):
    provider, _, _ = provider_components

    with pytest.raises(ValueError):
        provider.transcribe(b"sample audio", sample_rate)


def test_empty_recognition_result_returns_empty_text():
    class EmptyRecognizer(FakeRecognizer):

        def FinalResult(self):
            return json.dumps({"text": ""})

    provider = VoskSpeechRecognitionProvider(
        model_path="fake-model",
        model=object(),
        recognizer_factory=lambda model, rate: EmptyRecognizer(
            model, rate
        ),
    )

    assert provider.transcribe(b"sample audio", 16000) == ""


def test_invalid_json_result_raises_runtime_error():
    class InvalidRecognizer(FakeRecognizer):

        def FinalResult(self):
            return "not valid json"

    provider = VoskSpeechRecognitionProvider(
        model_path="fake-model",
        model=object(),
        recognizer_factory=lambda model, rate: InvalidRecognizer(
            model, rate
        ),
    )

    with pytest.raises(RuntimeError, match="invalid recognition response"):
        provider.transcribe(b"sample audio", 16000)


def test_non_string_transcription_raises_runtime_error():
    class InvalidTextRecognizer(FakeRecognizer):

        def FinalResult(self):
            return json.dumps({"text": 123})

    provider = VoskSpeechRecognitionProvider(
        model_path="fake-model",
        model=object(),
        recognizer_factory=lambda model, rate: InvalidTextRecognizer(
            model, rate
        ),
    )

    with pytest.raises(RuntimeError, match="invalid transcription"):
        provider.transcribe(b"sample audio", 16000)


def test_recognition_failure_is_wrapped():
    class FailingRecognizer(FakeRecognizer):

        def AcceptWaveform(self, audio_data):
            raise OSError("Audio processing failed")

    provider = VoskSpeechRecognitionProvider(
        model_path="fake-model",
        model=object(),
        recognizer_factory=lambda model, rate: FailingRecognizer(
            model, rate
        ),
    )

    with pytest.raises(RuntimeError, match="recognition failed"):
        provider.transcribe(b"sample audio", 16000)
        

def test_invalid_model_path_type_is_rejected():
    with pytest.raises(ValueError, match="model path is required"):
        VoskSpeechRecognitionProvider(
            model_path=None,
            model=object(),
            recognizer_factory=FakeRecognizerFactory(),
        )


def test_model_directory_must_exist(tmp_path):
    with pytest.raises(ValueError, match="does not exist"):
        VoskSpeechRecognitionProvider(
            model_path=str(tmp_path / "missing"),
        )


def test_invalid_recognizer_factory_is_rejected():
    with pytest.raises(TypeError, match="must be callable"):
        VoskSpeechRecognitionProvider(
            model_path="fake-model",
            model=object(),
            recognizer_factory="invalid",
        )


def test_invalid_json_list_response_raises_runtime_error():
    class InvalidStructureRecognizer(FakeRecognizer):
        def FinalResult(self):
            return json.dumps(["unexpected"])

    provider = VoskSpeechRecognitionProvider(
        model_path="fake-model",
        model=object(),
        recognizer_factory=lambda model, rate: (
            InvalidStructureRecognizer(model, rate)
        ),
    )

    with pytest.raises(RuntimeError, match="invalid response structure"):
        provider.transcribe(b"sample audio", 16000)


def test_missing_text_field_returns_empty_string():
    class MissingTextRecognizer(FakeRecognizer):
        def FinalResult(self):
            return json.dumps({"other": "value"})

    provider = VoskSpeechRecognitionProvider(
        model_path="fake-model",
        model=object(),
        recognizer_factory=lambda model, rate: (
            MissingTextRecognizer(model, rate)
        ),
    )

    assert provider.transcribe(b"sample audio", 16000) == ""


import sys
from types import ModuleType


def test_model_loads_successfully_with_default_factory(
    monkeypatch,
    tmp_path,
):
    fake_vosk = ModuleType("vosk")

    class FakeModel:
        def __init__(self, path):
            self.path = path

    fake_vosk.Model = FakeModel
    fake_vosk.KaldiRecognizer = FakeRecognizer

    monkeypatch.setitem(sys.modules, "vosk", fake_vosk)

    model_dir = tmp_path / "model"
    model_dir.mkdir()

    provider = VoskSpeechRecognitionProvider(str(model_dir))

    assert isinstance(provider.model, FakeModel)
    assert provider.model.path == str(model_dir)
    assert provider.recognizer_factory is FakeRecognizer


def test_model_loading_exception_is_wrapped(
    monkeypatch,
    tmp_path,
):
    fake_vosk = ModuleType("vosk")

    class FailingModel:
        def __init__(self, path):
            raise OSError("Model loading failed")

    fake_vosk.Model = FailingModel
    fake_vosk.KaldiRecognizer = FakeRecognizer

    monkeypatch.setitem(sys.modules, "vosk", fake_vosk)

    model_dir = tmp_path / "model"
    model_dir.mkdir()

    with pytest.raises(RuntimeError, match="Unable to load"):
        VoskSpeechRecognitionProvider(str(model_dir))


def test_vosk_missing_during_model_loading(
    monkeypatch,
    tmp_path,
):
    import builtins

    original_import = builtins.__import__

    def blocked_import(name, *args, **kwargs):
        if name == "vosk":
            raise ImportError("Vosk unavailable")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked_import)

    model_dir = tmp_path / "model"
    model_dir.mkdir()

    with pytest.raises(RuntimeError, match="Vosk is not installed"):
        VoskSpeechRecognitionProvider(str(model_dir))


def test_vosk_missing_when_model_is_injected(monkeypatch):
    import builtins

    original_import = builtins.__import__

    def blocked_import(name, *args, **kwargs):
        if name == "vosk":
            raise ImportError("Vosk unavailable")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked_import)

    with pytest.raises(RuntimeError, match="Vosk is not installed"):
        VoskSpeechRecognitionProvider(
            model_path="fake-model",
            model=object(),
        )

def test_custom_recognizer_factory_is_preserved_when_model_loads(
    monkeypatch,
    tmp_path,
):
    fake_vosk = ModuleType("vosk")

    class FakeModel:
        def __init__(self, path):
            self.path = path

    fake_vosk.Model = FakeModel
    fake_vosk.KaldiRecognizer = FakeRecognizer

    monkeypatch.setitem(sys.modules, "vosk", fake_vosk)

    model_dir = tmp_path / "model"
    model_dir.mkdir()

    custom_factory = FakeRecognizerFactory()

    provider = VoskSpeechRecognitionProvider(
        model_path=str(model_dir),
        recognizer_factory=custom_factory,
    )

    assert provider.recognizer_factory is custom_factory
