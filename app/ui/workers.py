from __future__ import annotations

import threading
import time
from typing import Any

from PySide6.QtCore import QThread, Signal

from app.core.error_handle import handle_exception


def _safe_worker_error(exc: Exception, context: str) -> str:
    if isinstance(exc, (ValueError, RuntimeError)):
        return str(exc)
    return handle_exception(exc, context)


class TextInteractionWorker(QThread):
    """Process a typed user request off the Qt UI thread and optionally speak it."""

    response_ready = Signal(str)
    speaking_started = Signal()
    speech_word = Signal(str)
    speaking_finished = Signal()
    error_occurred = Signal(str)

    def __init__(
        self,
        assistant: Any,
        message: str,
        *,
        voice_assistant: Any | None = None,
        speak_response: bool = False,
    ) -> None:
        super().__init__()
        self._assistant = assistant
        self._message = message
        self._voice_assistant = voice_assistant
        self._speak_response = speak_response
        self._stop_event = threading.Event()

    def request_stop(self) -> None:
        self._stop_event.set()
        if self._voice_assistant is not None:
            try:
                self._voice_assistant.stop()
            except Exception:
                pass

    def run(self) -> None:
        try:
            response = self._assistant.respond(self._message)
            self.response_ready.emit(response)

            if (
                self._speak_response
                and self._voice_assistant is not None
                and isinstance(response, str)
                and response.strip()
                and not self._stop_event.is_set()
            ):
                self.speaking_started.emit()
                try:
                    self._voice_assistant.speak_text(
                        response,
                        word_callback=self.speech_word.emit,
                        stop_event=self._stop_event,
                    )
                finally:
                    self.speaking_finished.emit()
        except Exception as exc:
            self.error_occurred.emit(_safe_worker_error(exc, "Text interaction"))


class VoiceInteractionWorker(QThread):
    """Run VAD speech capture, routing/AI, and synchronized TTS off the UI thread."""

    state_changed = Signal(str)
    audio_level = Signal(float)
    speech_detected = Signal()
    recognized = Signal(str)
    response_ready = Signal(object)
    speech_word = Signal(str)
    empty_recognition = Signal()
    error_occurred = Signal(str)

    def __init__(
        self,
        voice_assistant: Any,
        *,
        continuous: bool = False,
        silence_duration: float = 1.2,
        silence_threshold: float = 0.015,
        max_duration: float = 15.0,
        auto_speak: bool = True,
    ) -> None:
        super().__init__()
        self._voice_assistant = voice_assistant
        self._continuous = continuous
        self._silence_duration = silence_duration
        self._silence_threshold = silence_threshold
        self._max_duration = max_duration
        self._auto_speak = auto_speak
        self._stop_event = threading.Event()
        self._speech_stop_event = threading.Event()

    def request_stop(self) -> None:
        """Stop listening or speaking immediately."""
        self._stop_event.set()
        self._speech_stop_event.set()
        try:
            self._voice_assistant.stop()
        except Exception:
            pass

    def interrupt_speaking(self) -> None:
        """Interrupt active speech playback without cancelling continuous loop."""
        self._speech_stop_event.set()
        try:
            self._voice_assistant.stop()
        except Exception:
            pass

    def run(self) -> None:
        try:
            while not self._stop_event.is_set():
                self._speech_stop_event.clear()
                self.state_changed.emit("listening")

                recognized_text = self._voice_assistant.listen_once(
                    max_duration_seconds=self._max_duration,
                    silence_duration_seconds=self._silence_duration,
                    initial_wait_seconds=8.0 if self._continuous else 6.5,
                    silence_threshold=self._silence_threshold,
                    stop_event=self._stop_event,
                    level_callback=self.audio_level.emit,
                    speech_started_callback=self.speech_detected.emit,
                )

                if self._stop_event.is_set() and not recognized_text:
                    break

                if not recognized_text:
                    self.empty_recognition.emit()
                    if self._continuous and not self._stop_event.is_set():
                        time.sleep(0.15)
                        continue
                    break

                self.recognized.emit(recognized_text)
                self.state_changed.emit("thinking")

                result = self._voice_assistant.process_recognized_text(
                    recognized_text
                )
                self.response_ready.emit(result)

                if (
                    self._auto_speak
                    and result.response_text
                    and not self._stop_event.is_set()
                ):
                    self.state_changed.emit("speaking")
                    self._voice_assistant.speak_text(
                        result.response_text,
                        word_callback=self.speech_word.emit,
                        stop_event=self._speech_stop_event,
                    )

                if not self._continuous or self._stop_event.is_set():
                    break

                time.sleep(0.25)

        except Exception as exc:
            self.error_occurred.emit(_safe_worker_error(exc, "Voice interaction"))


class TestVoiceWorker(QThread):
    """Speak a sample phrase asynchronously when testing voice settings."""

    speaking_started = Signal()
    speech_word = Signal(str)
    finished_ok = Signal()
    error_occurred = Signal(str)

    def __init__(self, voice_assistant: Any, sample_text: str) -> None:
        super().__init__()
        self._voice_assistant = voice_assistant
        self._sample_text = sample_text
        self._stop_event = threading.Event()

    def request_stop(self) -> None:
        self._stop_event.set()
        try:
            self._voice_assistant.stop()
        except Exception:
            pass

    def run(self) -> None:
        try:
            self.speaking_started.emit()
            self._voice_assistant.speak_text(
                self._sample_text,
                word_callback=self.speech_word.emit,
                stop_event=self._stop_event,
            )
            self.finished_ok.emit()
        except Exception as exc:
            self.error_occurred.emit(_safe_worker_error(exc, "Voice test"))
