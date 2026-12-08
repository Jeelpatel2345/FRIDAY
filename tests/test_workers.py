
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.ui import workers


def capture_signals(worker):
    """Capture signals emitted while run() executes synchronously."""
    signals = {}

    for name in (
        "response_ready",
        "speaking_started",
        "speech_word",
        "speaking_finished",
        "error_occurred",
        "state_changed",
        "audio_level",
        "speech_detected",
        "recognized",
        "empty_recognition",
        "finished_ok",
    ):
        signal = getattr(worker, name, None)
        if signal is not None:
            signals[name] = []
            signal.connect(
                lambda value=None, key=name: signals[key].append(value)
            )

    return signals


class FakeAssistant:
    def __init__(self, response="Assistant response"):
        self.response = response
        self.respond = Mock(side_effect=self._respond)

    def _respond(self, message):
        return self.response


class FakeVoiceAssistant:
    def __init__(self, recognized_text="hello", result=None):
        self.recognized_text = recognized_text
        self.result = result or SimpleNamespace(
            response_text="Voice response"
        )
        self.stop = Mock()
        self.speak_text = Mock()
        self.listen_once = Mock(
            side_effect=self._listen_once
        )
        self.process_recognized_text = Mock(
            return_value=self.result
        )

    def _listen_once(self, **kwargs):
        callback = kwargs.get("level_callback")
        if callback:
            callback(0.5)

        speech_callback = kwargs.get("speech_started_callback")
        if speech_callback:
            speech_callback()

        return self.recognized_text


# ---------------------------------------------------------------------
# TextInteractionWorker
# ---------------------------------------------------------------------

def test_text_worker_processes_message():
    assistant = FakeAssistant("Hello!")
    worker = workers.TextInteractionWorker(
        assistant,
        "Hi Friday",
    )
    signals = capture_signals(worker)

    worker.run()

    assistant.respond.assert_called_once_with("Hi Friday")
    assert signals["response_ready"] == ["Hello!"]
    assert signals["error_occurred"] == []


def test_text_worker_speaks_response():
    assistant = FakeAssistant("Hello!")
    voice = FakeVoiceAssistant()

    worker = workers.TextInteractionWorker(
        assistant,
        "Hi",
        voice_assistant=voice,
        speak_response=True,
    )
    signals = capture_signals(worker)

    worker.run()

    voice.speak_text.assert_called_once()
    args, kwargs = voice.speak_text.call_args
    assert args == ("Hello!",)
    assert callable(kwargs["word_callback"])
    assert kwargs["stop_event"] is worker._stop_event
    assert signals["speaking_started"] == [None]
    assert signals["speaking_finished"] == [None]


def test_text_worker_does_not_speak_when_disabled():
    voice = FakeVoiceAssistant()
    worker = workers.TextInteractionWorker(
        FakeAssistant("Hello"),
        "Hi",
        voice_assistant=voice,
        speak_response=False,
    )

    worker.run()

    voice.speak_text.assert_not_called()


@pytest.mark.parametrize(
    "response",
    ["", "   ", None, 123],
)
def test_text_worker_skips_invalid_or_empty_speech(response):
    voice = FakeVoiceAssistant()
    worker = workers.TextInteractionWorker(
        FakeAssistant(response),
        "Hi",
        voice_assistant=voice,
        speak_response=True,
    )

    worker.run()

    voice.speak_text.assert_not_called()


def test_text_worker_skips_speech_after_stop():
    voice = FakeVoiceAssistant()
    worker = workers.TextInteractionWorker(
        FakeAssistant("Hello"),
        "Hi",
        voice_assistant=voice,
        speak_response=True,
    )

    worker._stop_event.set()
    worker.run()

    voice.speak_text.assert_not_called()


def test_text_worker_request_stop():
    voice = FakeVoiceAssistant()
    worker = workers.TextInteractionWorker(
        FakeAssistant(),
        "Hi",
        voice_assistant=voice,
    )

    worker.request_stop()

    assert worker._stop_event.is_set()
    voice.stop.assert_called_once()


def test_text_worker_request_stop_handles_voice_error():
    voice = FakeVoiceAssistant()
    voice.stop.side_effect = RuntimeError("stop failed")

    worker = workers.TextInteractionWorker(
        FakeAssistant(),
        "Hi",
        voice_assistant=voice,
    )

    worker.request_stop()

    assert worker._stop_event.is_set()


def test_text_worker_request_stop_without_voice():
    worker = workers.TextInteractionWorker(
        FakeAssistant(),
        "Hi",
    )

    worker.request_stop()

    assert worker._stop_event.is_set()


def test_text_worker_assistant_error():
    assistant = FakeAssistant()
    assistant.respond.side_effect = RuntimeError("assistant failed")

    worker = workers.TextInteractionWorker(assistant, "Hi")
    signals = capture_signals(worker)

    worker.run()

    assert signals["error_occurred"] == ["assistant failed"]


def test_text_worker_speech_error_emits_finished_and_error():
    voice = FakeVoiceAssistant()
    voice.speak_text.side_effect = RuntimeError("speech failed")

    worker = workers.TextInteractionWorker(
        FakeAssistant("Hello"),
        "Hi",
        voice_assistant=voice,
        speak_response=True,
    )
    signals = capture_signals(worker)

    worker.run()

    assert signals["speaking_started"] == [None]
    assert signals["speaking_finished"] == [None]
    assert signals["error_occurred"] == ["speech failed"]


# ---------------------------------------------------------------------
# VoiceInteractionWorker
# ---------------------------------------------------------------------

def test_voice_worker_empty_recognition_stops_single_run():
    voice = FakeVoiceAssistant(recognized_text="")
    worker = workers.VoiceInteractionWorker(voice)
    signals = capture_signals(worker)

    worker.run()

    assert signals["empty_recognition"] == [None]
    assert signals["error_occurred"] == []
    voice.process_recognized_text.assert_not_called()


def test_voice_worker_recognizes_and_processes_text():
    voice = FakeVoiceAssistant()
    worker = workers.VoiceInteractionWorker(
        voice,
        auto_speak=False,
    )
    signals = capture_signals(worker)

    worker.run()

    voice.process_recognized_text.assert_called_once_with("hello")
    assert signals["recognized"] == ["hello"]
    assert signals["response_ready"] == [voice.result]
    assert signals["state_changed"] == ["listening", "thinking"]
    assert signals["audio_level"] == [0.5]
    assert signals["speech_detected"] == [None]


def test_voice_worker_speaks_response():
    voice = FakeVoiceAssistant()
    worker = workers.VoiceInteractionWorker(voice)
    signals = capture_signals(worker)

    worker.run()

    voice.speak_text.assert_called_once()
    args, kwargs = voice.speak_text.call_args
    assert args == ("Voice response",)
    assert callable(kwargs["word_callback"])
    assert kwargs["stop_event"] is worker._speech_stop_event
    assert signals["state_changed"] == [
        "listening",
        "thinking",
        "speaking",
    ]


def test_voice_worker_does_not_speak_empty_response():
    voice = FakeVoiceAssistant(
        result=SimpleNamespace(response_text="")
    )
    worker = workers.VoiceInteractionWorker(voice)
    signals = capture_signals(worker)

    worker.run()

    voice.speak_text.assert_not_called()
    assert signals["state_changed"] == ["listening", "thinking"]


def test_voice_worker_request_stop():
    voice = FakeVoiceAssistant()
    worker = workers.VoiceInteractionWorker(voice)

    worker.request_stop()

    assert worker._stop_event.is_set()
    assert worker._speech_stop_event.is_set()
    voice.stop.assert_called_once()


def test_voice_worker_request_stop_handles_voice_error():
    voice = FakeVoiceAssistant()
    voice.stop.side_effect = RuntimeError("stop failed")
    worker = workers.VoiceInteractionWorker(voice)

    worker.request_stop()

    assert worker._stop_event.is_set()
    assert worker._speech_stop_event.is_set()


def test_voice_worker_interrupt_speaking():
    voice = FakeVoiceAssistant()
    worker = workers.VoiceInteractionWorker(voice)

    worker.interrupt_speaking()

    assert worker._speech_stop_event.is_set()
    assert not worker._stop_event.is_set()
    voice.stop.assert_called_once()


def test_voice_worker_interrupt_handles_voice_error():
    voice = FakeVoiceAssistant()
    voice.stop.side_effect = RuntimeError("stop failed")
    worker = workers.VoiceInteractionWorker(voice)

    worker.interrupt_speaking()

    assert worker._speech_stop_event.is_set()


def test_voice_worker_stops_when_stop_requested_before_run():
    voice = FakeVoiceAssistant(recognized_text="")
    worker = workers.VoiceInteractionWorker(voice)
    signals = capture_signals(worker)

    worker.request_stop()
    worker.run()

    assert signals["state_changed"] == []
    assert signals["error_occurred"] == []


def test_voice_worker_stops_when_listen_requests_stop():
    voice = FakeVoiceAssistant(recognized_text="")

    def listen_and_stop(**kwargs):
        worker._stop_event.set()
        return ""

    voice.listen_once.side_effect = listen_and_stop

    worker = workers.VoiceInteractionWorker(voice)
    signals = capture_signals(worker)

    worker.run()

    assert signals["empty_recognition"] == []
    assert signals["error_occurred"] == []


def test_voice_worker_continuous_empty_recognition_then_stop(monkeypatch):
    voice = FakeVoiceAssistant()
    worker = workers.VoiceInteractionWorker(
        voice,
        continuous=True,
    )
    calls = []

    def listen(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return ""
        worker._stop_event.set()
        return ""

    voice.listen_once.side_effect = listen
    signals = capture_signals(worker)
    sleeps = []
    monkeypatch.setattr(
        workers.time,
        "sleep",
        lambda duration: sleeps.append(duration),
    )

    worker.run()

    assert len(calls) == 2
    assert calls[0]["initial_wait_seconds"] == 8.0
    assert sleeps == [0.15]
    assert signals["empty_recognition"] == [None]


def test_voice_worker_continuous_mode_repeats(monkeypatch):
    voice = FakeVoiceAssistant(
        result=SimpleNamespace(response_text="")
    )
    worker = workers.VoiceInteractionWorker(
        voice,
        continuous=True,
        auto_speak=False,
    )
    calls = []

    def listen(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return "first request"

        worker._stop_event.set()
        return ""

    voice.listen_once.side_effect = listen
    signals = capture_signals(worker)
    sleeps = []

    monkeypatch.setattr(
        workers.time,
        "sleep",
        lambda duration: sleeps.append(duration),
    )

    worker.run()

    assert len(calls) == 2
    assert calls[0]["initial_wait_seconds"] == 8.0
    assert sleeps == [0.25]
    assert signals["recognized"] == ["first request"]


def test_voice_worker_non_continuous_initial_wait():
    voice = FakeVoiceAssistant(recognized_text="")
    worker = workers.VoiceInteractionWorker(
        voice,
        continuous=False,
    )

    worker.run()

    assert (
        voice.listen_once.call_args.kwargs["initial_wait_seconds"]
        == 6.5
    )


def test_voice_worker_process_error():
    voice = FakeVoiceAssistant()
    voice.process_recognized_text.side_effect = RuntimeError(
        "processing failed"
    )
    worker = workers.VoiceInteractionWorker(voice)
    signals = capture_signals(worker)

    worker.run()

    assert signals["error_occurred"] == ["processing failed"]


def test_voice_worker_listen_error():
    voice = FakeVoiceAssistant()
    voice.listen_once.side_effect = RuntimeError("listen failed")
    worker = workers.VoiceInteractionWorker(voice)
    signals = capture_signals(worker)

    worker.run()

    assert signals["error_occurred"] == ["listen failed"]


def test_voice_worker_speech_error():
    voice = FakeVoiceAssistant()
    voice.speak_text.side_effect = RuntimeError("speech failed")
    worker = workers.VoiceInteractionWorker(voice)
    signals = capture_signals(worker)

    worker.run()

    assert signals["error_occurred"] == ["speech failed"]


def test_voice_worker_stop_during_processing_skips_speech():
    voice = FakeVoiceAssistant()

    def process_and_stop(text):
        worker._stop_event.set()
        return SimpleNamespace(response_text="Response")

    voice.process_recognized_text.side_effect = process_and_stop

    worker = workers.VoiceInteractionWorker(voice)
    signals = capture_signals(worker)

    worker.run()

    voice.speak_text.assert_not_called()
    assert signals["response_ready"]


# ---------------------------------------------------------------------
# TestVoiceWorker
# ---------------------------------------------------------------------

def test_test_voice_worker_speaks_sample():
    voice = FakeVoiceAssistant()
    worker = workers.TestVoiceWorker(
        voice,
        "Testing Friday voice",
    )
    signals = capture_signals(worker)

    worker.run()

    voice.speak_text.assert_called_once()
    args, kwargs = voice.speak_text.call_args
    assert args == ("Testing Friday voice",)
    assert callable(kwargs["word_callback"])
    assert kwargs["stop_event"] is worker._stop_event
    assert signals["speaking_started"] == [None]
    assert signals["finished_ok"] == [None]
    assert signals["error_occurred"] == []


def test_test_voice_worker_request_stop():
    voice = FakeVoiceAssistant()
    worker = workers.TestVoiceWorker(voice, "Test")

    worker.request_stop()

    assert worker._stop_event.is_set()
    voice.stop.assert_called_once()


def test_test_voice_worker_request_stop_handles_voice_error():
    voice = FakeVoiceAssistant()
    voice.stop.side_effect = RuntimeError("stop failed")
    worker = workers.TestVoiceWorker(voice, "Test")

    worker.request_stop()

    assert worker._stop_event.is_set()


def test_test_voice_worker_speech_error():
    voice = FakeVoiceAssistant()
    voice.speak_text.side_effect = RuntimeError("playback failed")
    worker = workers.TestVoiceWorker(voice, "Test")
    signals = capture_signals(worker)

    worker.run()

    assert signals["speaking_started"] == [None]
    assert signals["finished_ok"] == []
    assert signals["error_occurred"] == ["playback failed"]
