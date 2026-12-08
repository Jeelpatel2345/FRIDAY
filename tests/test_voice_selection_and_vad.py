from __future__ import annotations

import struct
import threading
from types import SimpleNamespace

import pytest

from app.voice.audio_capture import AudioCapture
from app.voice.base import VoiceDescriptor
from app.voice.pyttsx3_provider import Pyttsx3Provider
from app.voice.speech_to_text import SpeechToTextService


class FakeVoicesEngine:
    def __init__(self, voices, fail_missing_voice: bool = False):
        self.voices = voices
        self.fail_missing_voice = fail_missing_voice
        self.properties = {}
        self.spoken = []

    def getProperty(self, name):
        if name == "voices":
            return self.voices
        return self.properties.get(name)

    def setProperty(self, name, value):
        if name == "voice" and self.fail_missing_voice:
            ids = {v.id for v in self.voices}
            if value not in ids:
                raise ValueError(f"Unknown voice id: {value}")
        self.properties[name] = value

    def say(self, text):
        self.spoken.append(text)

    def runAndWait(self):
        pass

    def stop(self):
        pass


def test_pyttsx3_prefers_female_voice_over_male_default():
    david = SimpleNamespace(
        id="voice-david",
        name="Microsoft David Desktop",
        gender="Male",
        languages=["en-US"],
    )
    zira = SimpleNamespace(
        id="voice-zira",
        name="Microsoft Zira Desktop",
        gender="Female",
        languages=["en-US"],
    )
    engine = FakeVoicesEngine([david, zira])

    provider = Pyttsx3Provider(engine=engine, gender_preference="female", language="en-US")

    assert provider.voice_id == "voice-zira"
    assert engine.properties["voice"] == "voice-zira"


def test_pyttsx3_infers_female_voice_when_gender_metadata_missing():
    male = SimpleNamespace(id="id-1", name="Microsoft Ravi", gender=None, languages=["en-IN"])
    female = SimpleNamespace(id="id-2", name="Microsoft Heera", gender=None, languages=["en-IN"])
    engine = FakeVoicesEngine([male, female])

    provider = Pyttsx3Provider(engine=engine, language="en-IN")

    assert provider.voice_id == "id-2"
    voices = provider.list_voices()
    assert [v.gender for v in voices] == ["male", "female"]


def test_pyttsx3_falls_back_gracefully_when_requested_voice_missing():
    david = SimpleNamespace(id="voice-david", name="Microsoft David", gender="Male", languages=["en-US"])
    zira = SimpleNamespace(id="voice-zira", name="Microsoft Zira", gender="Female", languages=["en-US"])
    engine = FakeVoicesEngine([david, zira], fail_missing_voice=True)

    provider = Pyttsx3Provider(voice_id="missing-voice-id", engine=engine)

    assert provider.voice_id == "voice-zira"
    assert engine.properties["voice"] == "voice-zira"


def test_pyttsx3_configure_updates_rate_volume_and_voice():
    david = SimpleNamespace(id="voice-david", name="Microsoft David", gender="Male", languages=["en-US"])
    zira = SimpleNamespace(id="voice-zira", name="Microsoft Zira", gender="Female", languages=["en-US"])
    engine = FakeVoicesEngine([david, zira])
    provider = Pyttsx3Provider(engine=engine)

    provider.configure(rate=205, volume=0.75, voice_id="voice-david", language="en-US")

    assert provider.rate == 205
    assert provider.volume == 0.75
    assert provider.voice_id == "voice-david"
    assert engine.properties["rate"] == 205
    assert engine.properties["volume"] == 0.75
    assert engine.properties["voice"] == "voice-david"


def _make_pcm_chunk(amplitude: int, frames: int = 800) -> bytes:
    return struct.pack(f"<{frames}h", *([amplitude] * frames))


class FakeRawInputStream:
    def __init__(self, chunks):
        self._chunks = list(chunks)
        self._index = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self, frames):
        if self._index < len(self._chunks):
            chunk = self._chunks[self._index]
            self._index += 1
            return chunk, False
        return _make_pcm_chunk(0, frames), False


class FakeStreamingAudioModule:
    def __init__(self, chunks):
        self.chunks = chunks

    def RawInputStream(self, **kwargs):
        return FakeRawInputStream(self.chunks)


def test_audio_capture_vad_stops_after_trailing_silence():
    quiet = _make_pcm_chunk(50, 800)
    loud = _make_pcm_chunk(6000, 800)
    chunks = [quiet, quiet, loud, loud, loud] + [quiet] * 30
    levels = []
    speech_started = []

    capture = AudioCapture(
        sample_rate=16000,
        channels=1,
        audio_module=FakeStreamingAudioModule(chunks),
    )

    audio_bytes = capture.record_until_silence(
        max_duration_seconds=5.0,
        silence_duration_seconds=0.25,
        initial_wait_seconds=2.0,
        silence_threshold=0.02,
        chunk_duration_seconds=0.05,
        level_callback=levels.append,
        speech_started_callback=lambda: speech_started.append(True),
    )

    assert len(audio_bytes) > 0
    assert speech_started == [True]
    assert any(lvl > 0.05 for lvl in levels)


def test_audio_capture_prevents_concurrent_capture_sessions():
    capture = AudioCapture(audio_module=FakeStreamingAudioModule([]))
    assert capture._capture_lock.acquire(blocking=False) is True
    try:
        with pytest.raises(RuntimeError, match="already active"):
            capture.record_until_silence()
    finally:
        capture._capture_lock.release()


def test_speech_to_text_listen_smart_returns_empty_when_no_speech():
    quiet = _make_pcm_chunk(10, 800)
    capture = AudioCapture(
        sample_rate=16000,
        audio_module=FakeStreamingAudioModule([quiet] * 5),
    )
    stop_event = threading.Event()
    stop_event.set()

    class DummyRecognizer:
        def transcribe(self, audio_data, sample_rate):
            raise AssertionError("transcribe should not be called on empty audio")

    service = SpeechToTextService(capture, DummyRecognizer())
    assert service.listen_smart(stop_event=stop_event) == ""
