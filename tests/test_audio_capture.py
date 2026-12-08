
import pytest

from app.voice.audio_capture import AudioCapture
import struct
import sys
from types import SimpleNamespace
import threading

from app.voice.audio_capture import (
    AudioCapture,
    _compute_rms_level,
)

class FakeRecording:
    def __init__(self, data=b"\x01\x00\x02\x00"):
        self.data = data

    def tobytes(self):
        return self.data


class FakeAudioModule:
    def __init__(self, recording=None, error=None):
        self.recording = recording or FakeRecording()
        self.error = error
        self.record_calls = []
        self.wait_calls = 0

    def rec(
        self,
        frames,
        samplerate,
        channels,
        dtype,
        device,
    ):
        self.record_calls.append(
            {
                "frames": frames,
                "samplerate": samplerate,
                "channels": channels,
                "dtype": dtype,
                "device": device,
            }
        )

        if self.error is not None:
            raise self.error

        return self.recording

    def wait(self):
        self.wait_calls += 1

# ---------------------------------------------------------
# RECORD UNTIL SILENCE TESTS
# ---------------------------------------------------------

def test_record_until_silence_detects_speech_and_silence():
    speech = struct.pack("<160h", *([10000] * 160))
    silence = struct.pack("<160h", *([0] * 160))

    audio = FakeStreamingAudio(
        chunks=[speech, silence, silence]
    )

    capture = AudioCapture(audio_module=audio)

    result = capture.record_until_silence(
        max_duration_seconds=1.0,
        silence_duration_seconds=0.1,
        initial_wait_seconds=0.5,
        chunk_duration_seconds=0.05,
    )

    assert result == speech + silence + silence
    assert audio.stream.read_calls == 3


def test_record_until_silence_preserves_pre_speech_audio():
    silence = struct.pack("<160h", *([0] * 160))
    speech = struct.pack("<160h", *([10000] * 160))

    audio = FakeStreamingAudio(
        chunks=[silence, silence, speech, silence]
    )

    capture = AudioCapture(audio_module=audio)

    result = capture.record_until_silence(
        max_duration_seconds=1.0,
        silence_duration_seconds=0.05,
        initial_wait_seconds=0.5,
        chunk_duration_seconds=0.05,
    )

    assert result == silence + silence + speech + silence


def test_record_until_silence_stops_after_initial_wait():
    silence = struct.pack("<160h", *([0] * 160))

    audio = FakeStreamingAudio(
        chunks=[silence, silence, silence]
    )

    capture = AudioCapture(audio_module=audio)

    result = capture.record_until_silence(
        max_duration_seconds=1.0,
        initial_wait_seconds=0.1,
        chunk_duration_seconds=0.05,
    )

    assert result == b""
    assert audio.stream.read_calls == 1


def test_record_until_silence_stops_at_max_duration():
    silence = struct.pack("<160h", *([0] * 160))

    audio = FakeStreamingAudio(
        chunks=[silence, silence, silence]
    )

    capture = AudioCapture(audio_module=audio)

    result = capture.record_until_silence(
        max_duration_seconds=0.15,
        initial_wait_seconds=1.0,
        chunk_duration_seconds=0.05,
    )

    assert result == b""
    assert audio.stream.read_calls == 2


def test_record_until_silence_respects_stop_event():
    silence = struct.pack("<160h", *([0] * 160))

    stop_event = __import__("threading").Event()
    stop_event.set()

    audio = FakeStreamingAudio(chunks=[silence])

    capture = AudioCapture(audio_module=audio)

    result = capture.record_until_silence(
        stop_event=stop_event,
    )

    assert result == b""
    assert audio.stream.read_calls == 0


def test_record_until_silence_calls_callbacks():
    speech = struct.pack("<160h", *([10000] * 160))
    silence = struct.pack("<160h", *([0] * 160))

    audio = FakeStreamingAudio(
        chunks=[speech, silence, silence]
    )

    levels = []
    speech_started = []

    capture = AudioCapture(audio_module=audio)

    capture.record_until_silence(
        max_duration_seconds=1.0,
        silence_duration_seconds=0.1,
        initial_wait_seconds=0.5,
        chunk_duration_seconds=0.05,
        level_callback=levels.append,
        speech_started_callback=lambda: speech_started.append(True),
    )

    assert len(levels) == 3
    assert levels[0] > 0
    assert speech_started == [True]


def test_record_until_silence_ignores_callback_errors():
    speech = struct.pack("<160h", *([10000] * 160))
    silence = struct.pack("<160h", *([0] * 160))

    audio = FakeStreamingAudio(
        chunks=[speech, silence, silence]
    )

    def failing_callback(*args):
        raise RuntimeError("Callback failed")

    capture = AudioCapture(audio_module=audio)

    result = capture.record_until_silence(
        max_duration_seconds=1.0,
        silence_duration_seconds=0.1,
        initial_wait_seconds=0.5,
        chunk_duration_seconds=0.05,
        level_callback=failing_callback,
        speech_started_callback=failing_callback,
    )

    assert result == speech + silence + silence


def test_record_until_silence_uses_fixed_recording_fallback():
    audio = FakeAudioModule()

    capture = AudioCapture(audio_module=audio)

    result = capture.record_until_silence(
        max_duration_seconds=2.0,
    )

    assert result == b"\x01\x00\x02\x00"
    assert audio.record_calls[0]["frames"] == 32000
    assert audio.wait_calls == 1
class FakeRawInputStream:
    def __init__(self, chunks=None, error=None, on_read=None, **kwargs):
        self.chunks = list(chunks or [])
        self.error = error
        self.on_read = on_read
        self.kwargs = kwargs
        self.read_calls = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self, frames):
        self.read_calls += 1

        if self.error is not None:
            raise self.error

        if self.on_read is not None:
            self.on_read()

        if self.chunks:
            return self.chunks.pop(0), False

        return b"", False


class FakeStreamingAudio:
    def __init__(self, chunks=None, error=None, on_read=None):
        self.stream = FakeRawInputStream(
            chunks=chunks,
            error=error,
            on_read=on_read,
        )
        self.stream_kwargs = None

    def RawInputStream(self, **kwargs):
        self.stream_kwargs = kwargs
        return self.stream

def test_record_until_silence_wraps_stream_errors():
    audio = FakeStreamingAudio(
        error=OSError("Microphone disconnected")
    )

    capture = AudioCapture(audio_module=audio)

    with pytest.raises(
        RuntimeError,
        match="Microphone audio recording failed",
    ):
        capture.record_until_silence(
            max_duration_seconds=1.0,
        )

    assert capture.is_capturing is False
    
def test_audio_capture_default_configuration():
    capture = AudioCapture()

    assert capture.sample_rate == 16000
    assert capture.channels == 1
    assert capture.device is None

# ---------------------------------------------------------
# RMS AUDIO LEVEL TESTS
# ---------------------------------------------------------

def test_compute_rms_level_with_empty_audio():
    assert _compute_rms_level(b"") == 0.0


def test_compute_rms_level_with_silent_audio():
    audio = struct.pack("<hhhh", 0, 0, 0, 0)

    assert _compute_rms_level(audio) == 0.0


def test_compute_rms_level_with_normal_audio():
    audio = struct.pack("<hhhh", 1000, -1000, 1000, -1000)

    level = _compute_rms_level(audio)

    assert 0.0 < level < 1.0


# ---------------------------------------------------------
# AUDIO MODULE LOADING TESTS
# ---------------------------------------------------------

def test_get_audio_module_returns_injected_module():
    audio = FakeAudioModule()
    capture = AudioCapture(audio_module=audio)

    assert capture._get_audio_module() is audio


def test_get_audio_module_loads_sounddevice_lazily(monkeypatch):
    fake_module = SimpleNamespace(query_devices=lambda: [])

    monkeypatch.setitem(sys.modules, "sounddevice", fake_module)

    capture = AudioCapture()

    assert capture._get_audio_module() is fake_module


def test_get_audio_module_raises_when_sounddevice_missing(monkeypatch):
    monkeypatch.setitem(sys.modules, "sounddevice", None)

    capture = AudioCapture()

    with pytest.raises(RuntimeError, match="sounddevice is not installed"):
        capture._get_audio_module()


# ---------------------------------------------------------
# INPUT DEVICE DISCOVERY TESTS
# ---------------------------------------------------------

def test_list_input_devices_returns_input_devices():
    audio = SimpleNamespace(
        query_devices=lambda: [
            {"name": "Microphone A", "max_input_channels": 2},
            {"name": "Speaker", "max_input_channels": 0},
            {"name": "Microphone B", "max_input_channels": 1},
        ]
    )

    capture = AudioCapture(audio_module=audio)

    assert capture.list_input_devices() == [
        {"index": 0, "name": "Microphone A", "channels": 2},
        {"index": 2, "name": "Microphone B", "channels": 1},
    ]


def test_list_input_devices_returns_empty_on_query_error():
    def raise_error():
        raise OSError("Audio device unavailable")

    capture = AudioCapture(
        audio_module=SimpleNamespace(query_devices=raise_error)
    )

    assert capture.list_input_devices() == []


def test_list_input_devices_handles_invalid_channel_values():
    audio = SimpleNamespace(
        query_devices=lambda: [
            {"name": "Invalid", "max_input_channels": "invalid"},
            {"name": "Valid", "max_input_channels": 1},
        ]
    )

    capture = AudioCapture(audio_module=audio)

    assert capture.list_input_devices() == [
        {"index": 1, "name": "Valid", "channels": 1}
    ]


def test_list_input_devices_handles_missing_device_name():
    audio = SimpleNamespace(
        query_devices=lambda: [
            {"max_input_channels": 1}
        ]
    )

    capture = AudioCapture(audio_module=audio)

    assert capture.list_input_devices() == [
        {"index": 0, "name": "Input 0", "channels": 1}
    ]


# ---------------------------------------------------------
# DEVICE SELECTION TESTS
# ---------------------------------------------------------

def test_set_device_updates_device():
    capture = AudioCapture()

    capture.set_device(2)

    assert capture.device == 2


def test_set_device_accepts_none():
    capture = AudioCapture(device=1)

    capture.set_device(None)

    assert capture.device is None


@pytest.mark.parametrize("device", [-1, True, 1.5, "1"])
def test_set_device_rejects_invalid_values(device):
    capture = AudioCapture()

    with pytest.raises(ValueError):
        capture.set_device(device)


# ---------------------------------------------------------
# CAPTURE STATE AND LOCK TESTS
# ---------------------------------------------------------

def test_is_capturing_reflects_capture_lock():
    capture = AudioCapture()

    assert capture.is_capturing is False

    capture._capture_lock.acquire()

    try:
        assert capture.is_capturing is True
    finally:
        capture._capture_lock.release()

    assert capture.is_capturing is False


def test_record_rejects_concurrent_capture():
    capture = AudioCapture(audio_module=FakeAudioModule())

    capture._capture_lock.acquire()

    try:
        with pytest.raises(
            RuntimeError,
            match="already active",
        ):
            capture.record()
    finally:
        capture._capture_lock.release()

def test_audio_capture_custom_configuration():
    capture = AudioCapture(
        sample_rate=44100,
        channels=2,
        device=1,
    )

    assert capture.sample_rate == 44100
    assert capture.channels == 2
    assert capture.device == 1


@pytest.mark.parametrize(
    "sample_rate",
    [0, -1, True, 16000.5],
)
def test_invalid_sample_rate(sample_rate):
    with pytest.raises(ValueError):
        AudioCapture(sample_rate=sample_rate)


@pytest.mark.parametrize(
    "channels",
    [0, -1, True, 1.5],
)
def test_invalid_channels(channels):
    with pytest.raises(ValueError):
        AudioCapture(channels=channels)


@pytest.mark.parametrize(
    "device",
    [-1, True, 1.5],
)
def test_invalid_device(device):
    with pytest.raises(ValueError):
        AudioCapture(device=device)


@pytest.mark.parametrize(
    "duration",
    [0, -1, True, float("inf"), float("nan"), "5"],
)
def test_invalid_recording_duration(duration):
    capture = AudioCapture(
        audio_module=FakeAudioModule()
    )

    with pytest.raises(ValueError):
        capture.record(duration)


def test_record_returns_raw_audio_bytes():
    audio = FakeAudioModule()
    capture = AudioCapture(audio_module=audio)

    result = capture.record(2)

    assert result == b"\x01\x00\x02\x00"


def test_record_uses_configured_audio_settings():
    audio = FakeAudioModule()

    capture = AudioCapture(
        sample_rate=16000,
        channels=1,
        device=1,
        audio_module=audio,
    )

    capture.record(2)

    assert audio.record_calls == [
        {
            "frames": 32000,
            "samplerate": 16000,
            "channels": 1,
            "dtype": "int16",
            "device": 1,
        }
    ]


def test_record_waits_for_audio_completion():
    audio = FakeAudioModule()
    capture = AudioCapture(audio_module=audio)

    capture.record()

    assert audio.wait_calls == 1


def test_record_uses_default_device_when_not_configured():
    audio = FakeAudioModule()
    capture = AudioCapture(audio_module=audio)

    capture.record()

    assert audio.record_calls[0]["device"] is None


def test_record_rejects_empty_audio():
    audio = FakeAudioModule(
        recording=FakeRecording(data=b"")
    )

    capture = AudioCapture(audio_module=audio)

    with pytest.raises(RuntimeError, match="empty"):
        capture.record()


def test_record_wraps_microphone_errors():
    audio = FakeAudioModule(
        error=OSError("Microphone unavailable")
    )

    capture = AudioCapture(audio_module=audio)

    with pytest.raises(
        RuntimeError,
        match="Microphone audio recording failed",
    ):
        capture.record()


def test_record_rejects_invalid_recording_object():
    class InvalidRecording:
        pass

    audio = FakeAudioModule(
        recording=InvalidRecording()
    )

    capture = AudioCapture(audio_module=audio)

    with pytest.raises(
        RuntimeError,
        match="invalid recording",
    ):
        capture.record()


def test_audio_module_is_loaded_lazily():
    capture = AudioCapture()

    assert capture._audio_module is None


def test_recording_too_short_is_rejected():
    audio = FakeAudioModule()
    capture = AudioCapture(
        sample_rate=1,
        audio_module=audio,
    )

    with pytest.raises(ValueError, match="too short"):
        capture.record(0.1)

# ---------------------------------------------------------
# FINAL AUDIO CAPTURE EDGE-CASE TESTS
# ---------------------------------------------------------

def test_record_until_silence_rejects_concurrent_capture():
    capture = AudioCapture(audio_module=FakeAudioModule())
    capture._capture_lock.acquire()

    try:
        with pytest.raises(RuntimeError, match="already active"):
            capture.record_until_silence()
    finally:
        capture._capture_lock.release()


def test_record_until_silence_rejects_invalid_threshold():
    capture = AudioCapture(audio_module=FakeStreamingAudio())

    for threshold in [-0.1, 1.1, True, "invalid"]:
        with pytest.raises(ValueError, match="silence_threshold"):
            capture.record_until_silence(
                silence_threshold=threshold
            )


@pytest.mark.parametrize(
    "parameter",
    [
        "max_duration_seconds",
        "silence_duration_seconds",
        "initial_wait_seconds",
        "chunk_duration_seconds",
    ],
)
def test_record_until_silence_rejects_invalid_durations(parameter):
    capture = AudioCapture(audio_module=FakeStreamingAudio())

    invalid_values = [0, -1, True, float("inf"), float("nan"), "invalid"]

    for value in invalid_values:
        with pytest.raises(ValueError):
            capture.record_until_silence(**{parameter: value})


def test_record_until_silence_skips_empty_chunks():
    speech = struct.pack("<160h", *([10000] * 160))
    silence = struct.pack("<160h", *([0] * 160))

    audio = FakeStreamingAudio(
        chunks=[b"", speech, silence, silence]
    )

    capture = AudioCapture(audio_module=audio)

    result = capture.record_until_silence(
        max_duration_seconds=1.0,
        silence_duration_seconds=0.1,
        initial_wait_seconds=0.5,
        chunk_duration_seconds=0.05,
    )

    assert result == speech + silence + silence


def test_record_until_silence_releases_lock_after_error():
    audio = FakeStreamingAudio(
        error=OSError("Stream failure")
    )

    capture = AudioCapture(audio_module=audio)

    with pytest.raises(RuntimeError, match="recording failed"):
        capture.record_until_silence()

    assert capture.is_capturing is False


def test_fixed_recording_fallback_rejects_invalid_recording():
    class InvalidRecording:
        pass

    audio = FakeAudioModule(recording=InvalidRecording())
    capture = AudioCapture(audio_module=audio)

    with pytest.raises(RuntimeError, match="invalid recording"):
        capture.record_until_silence(max_duration_seconds=2.0)


def test_fixed_recording_fallback_rejects_empty_audio():
    audio = FakeAudioModule(
        recording=FakeRecording(data=b"")
    )

    capture = AudioCapture(audio_module=audio)

    with pytest.raises(RuntimeError, match="empty or invalid"):
        capture.record_until_silence(max_duration_seconds=2.0)


def test_record_until_silence_uses_configured_stream_settings():
    speech = struct.pack("<160h", *([10000] * 160))
    silence = struct.pack("<160h", *([0] * 160))

    audio = FakeStreamingAudio(
        chunks=[speech, silence, silence]
    )

    capture = AudioCapture(
        sample_rate=16000,
        channels=1,
        device=2,
        audio_module=audio,
    )

    capture.record_until_silence(
        max_duration_seconds=1.0,
        silence_duration_seconds=0.1,
        initial_wait_seconds=0.5,
        chunk_duration_seconds=0.05,
    )

    assert audio.stream_kwargs == {
        "samplerate": 16000,
        "blocksize": 800,
        "channels": 1,
        "dtype": "int16",
        "device": 2,
    }