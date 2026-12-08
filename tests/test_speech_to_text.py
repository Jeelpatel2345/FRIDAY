
import pytest

from app.voice.speech_to_text import SpeechToTextService


class FakeAudioCapture:
    def __init__(
        self,
        audio_data=b"\x01\x00\x02\x00",
        sample_rate=16000,
        error=None,
    ):
        self.audio_data = audio_data
        self.sample_rate = sample_rate
        self.error = error
        self.recorded_duration = None

    def record(self, duration_seconds=5.0):
        self.recorded_duration = duration_seconds

        if self.error is not None:
            raise self.error

        return self.audio_data


class FakeRecognitionProvider:
    def __init__(self, transcription="hello friday"):
        self.transcription = transcription
        self.audio_data = None
        self.sample_rate = None

    def transcribe(self, audio_data, sample_rate):
        self.audio_data = audio_data
        self.sample_rate = sample_rate
        return self.transcription


def test_speech_to_text_returns_recognized_text():
    capture = FakeAudioCapture()
    provider = FakeRecognitionProvider()

    service = SpeechToTextService(capture, provider)

    result = service.listen()

    assert result == "hello friday"


def test_speech_to_text_passes_audio_to_provider():
    capture = FakeAudioCapture()
    provider = FakeRecognitionProvider()

    service = SpeechToTextService(capture, provider)

    service.listen()

    assert provider.audio_data == b"\x01\x00\x02\x00"


def test_speech_to_text_passes_sample_rate_to_provider():
    capture = FakeAudioCapture(sample_rate=16000)
    provider = FakeRecognitionProvider()

    service = SpeechToTextService(capture, provider)

    service.listen()

    assert provider.sample_rate == 16000


def test_speech_to_text_uses_default_recording_duration():
    capture = FakeAudioCapture()
    provider = FakeRecognitionProvider()

    service = SpeechToTextService(capture, provider)

    service.listen()

    assert capture.recorded_duration == 5.0


def test_speech_to_text_accepts_custom_duration():
    capture = FakeAudioCapture()
    provider = FakeRecognitionProvider()

    service = SpeechToTextService(capture, provider)

    service.listen(duration_seconds=3.0)

    assert capture.recorded_duration == 3.0


def test_speech_to_text_strips_transcription():
    capture = FakeAudioCapture()
    provider = FakeRecognitionProvider(
        transcription="  hello friday  "
    )

    service = SpeechToTextService(capture, provider)

    assert service.listen() == "hello friday"


def test_speech_to_text_accepts_empty_transcription():
    capture = FakeAudioCapture()
    provider = FakeRecognitionProvider(transcription="")

    service = SpeechToTextService(capture, provider)

    assert service.listen() == ""


def test_speech_to_text_rejects_invalid_audio():
    capture = FakeAudioCapture(audio_data=None)
    provider = FakeRecognitionProvider()

    service = SpeechToTextService(capture, provider)

    with pytest.raises(RuntimeError, match="invalid audio"):
        service.listen()


def test_speech_to_text_rejects_non_string_transcription():
    capture = FakeAudioCapture()
    provider = FakeRecognitionProvider(transcription=None)

    service = SpeechToTextService(capture, provider)

    with pytest.raises(
        RuntimeError,
        match="invalid transcription",
    ):
        service.listen()


def test_speech_to_text_propagates_microphone_errors():
    capture = FakeAudioCapture(
        error=RuntimeError("Microphone unavailable")
    )
    provider = FakeRecognitionProvider()

    service = SpeechToTextService(capture, provider)

    with pytest.raises(
        RuntimeError,
        match="Microphone unavailable",
    ):
        service.listen()


def test_speech_to_text_rejects_invalid_audio_capture():
    provider = FakeRecognitionProvider()

    with pytest.raises(TypeError, match="record"):
        SpeechToTextService(object(), provider)


def test_speech_to_text_rejects_invalid_recognition_provider():
    capture = FakeAudioCapture()

    with pytest.raises(TypeError, match="transcribe"):
        SpeechToTextService(capture, object())


@pytest.mark.parametrize(
    "sample_rate",
    [0, -1, True, 16000.5, None],
)
def test_speech_to_text_rejects_invalid_sample_rate(sample_rate):
    capture = FakeAudioCapture(sample_rate=sample_rate)
    provider = FakeRecognitionProvider()

    with pytest.raises(ValueError, match="sample rate"):
        SpeechToTextService(capture, provider)

class FakeVADAudioCapture(FakeAudioCapture):
    def __init__(self, audio_data=b"\x01\x00\x02\x00"):
        super().__init__(audio_data=audio_data)
        self.vad_arguments = None

    def record_until_silence(self, **kwargs):
        self.vad_arguments = kwargs
        return self.audio_data


def test_listen_smart_uses_vad_recording():
    capture = FakeVADAudioCapture()
    provider = FakeRecognitionProvider()
    service = SpeechToTextService(capture, provider)

    result = service.listen_smart()

    assert result == "hello friday"
    assert provider.audio_data == b"\x01\x00\x02\x00"
    assert provider.sample_rate == 16000


def test_listen_smart_passes_vad_parameters_and_callbacks():
    capture = FakeVADAudioCapture()
    provider = FakeRecognitionProvider()
    service = SpeechToTextService(capture, provider)

    stop_event = __import__("threading").Event()
    levels = []
    speech_started = []

    def level_callback(level):
        levels.append(level)

    def speech_callback():
        speech_started.append(True)

    service.listen_smart(
        max_duration_seconds=10.0,
        silence_duration_seconds=2.0,
        initial_wait_seconds=3.0,
        silence_threshold=0.02,
        stop_event=stop_event,
        level_callback=level_callback,
        speech_started_callback=speech_callback,
    )

    assert capture.vad_arguments == {
        "max_duration_seconds": 10.0,
        "silence_duration_seconds": 2.0,
        "initial_wait_seconds": 3.0,
        "silence_threshold": 0.02,
        "stop_event": stop_event,
        "level_callback": level_callback,
        "speech_started_callback": speech_callback,
    }


def test_listen_smart_returns_empty_for_empty_audio():
    capture = FakeVADAudioCapture(audio_data=b"")
    provider = FakeRecognitionProvider()
    service = SpeechToTextService(capture, provider)

    assert service.listen_smart() == ""
    assert provider.audio_data is None


def test_listen_smart_rejects_invalid_audio():
    capture = FakeVADAudioCapture(audio_data=None)
    provider = FakeRecognitionProvider()
    service = SpeechToTextService(capture, provider)

    with pytest.raises(RuntimeError, match="invalid audio"):
        service.listen_smart()


def test_listen_smart_rejects_invalid_transcription():
    capture = FakeVADAudioCapture()
    provider = FakeRecognitionProvider(transcription=None)
    service = SpeechToTextService(capture, provider)

    with pytest.raises(RuntimeError, match="invalid transcription"):
        service.listen_smart()


def test_listen_smart_falls_back_to_normal_recording():
    capture = FakeAudioCapture()
    provider = FakeRecognitionProvider()
    service = SpeechToTextService(capture, provider)

    result = service.listen_smart(max_duration_seconds=3.0)

    assert result == "hello friday"
    assert capture.recorded_duration == 3.0


def test_listen_smart_limits_fallback_recording_to_five_seconds():
    capture = FakeAudioCapture()
    provider = FakeRecognitionProvider()
    service = SpeechToTextService(capture, provider)

    service.listen_smart(max_duration_seconds=10.0)

    assert capture.recorded_duration == 5.0


def test_listen_smart_strips_transcription():
    capture = FakeVADAudioCapture()
    provider = FakeRecognitionProvider(
        transcription="  hello friday  "
    )
    service = SpeechToTextService(capture, provider)

    assert service.listen_smart() == "hello friday"