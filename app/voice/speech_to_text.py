from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any


class SpeechToTextService:
    """Coordinate microphone recording and speech recognition."""

    def __init__(
        self,
        audio_capture: Any,
        recognition_provider: Any,
    ) -> None:
        if not callable(getattr(audio_capture, "record", None)):
            raise TypeError(
                "audio_capture must provide a callable record method."
            )

        if not callable(
            getattr(recognition_provider, "transcribe", None)
        ):
            raise TypeError(
                "recognition_provider must provide a callable "
                "transcribe method."
            )

        sample_rate = getattr(audio_capture, "sample_rate", None)

        if (
            isinstance(sample_rate, bool)
            or not isinstance(sample_rate, int)
            or sample_rate <= 0
        ):
            raise ValueError(
                "Audio capture must have a valid sample rate."
            )

        self.audio_capture = audio_capture
        self.recognition_provider = recognition_provider
        self.sample_rate = sample_rate

    def listen(self, duration_seconds: float = 5.0) -> str:
        """Record microphone audio and return recognized text."""

        audio_data = self.audio_capture.record(duration_seconds)

        if not isinstance(audio_data, bytes) or not audio_data:
            raise RuntimeError(
                "Audio capture returned empty or invalid audio data."
            )

        transcription = self.recognition_provider.transcribe(
            audio_data,
            self.sample_rate,
        )

        if not isinstance(transcription, str):
            raise RuntimeError(
                "Speech recognition returned an invalid transcription."
            )

        return transcription.strip()

    def listen_smart(
        self,
        *,
        max_duration_seconds: float = 15.0,
        silence_duration_seconds: float = 1.2,
        initial_wait_seconds: float = 6.0,
        silence_threshold: float = 0.015,
        stop_event: threading.Event | None = None,
        level_callback: Callable[[float], None] | None = None,
        speech_started_callback: Callable[[], None] | None = None,
    ) -> str:
        """Record until speech ends (VAD) and transcribe recognized text."""

        record_vad = getattr(self.audio_capture, "record_until_silence", None)
        if callable(record_vad):
            audio_data = record_vad(
                max_duration_seconds=max_duration_seconds,
                silence_duration_seconds=silence_duration_seconds,
                initial_wait_seconds=initial_wait_seconds,
                silence_threshold=silence_threshold,
                stop_event=stop_event,
                level_callback=level_callback,
                speech_started_callback=speech_started_callback,
            )
        else:
            audio_data = self.audio_capture.record(
                min(5.0, max_duration_seconds)
            )

        if audio_data == b"":
            return ""

        if not isinstance(audio_data, bytes):
            raise RuntimeError(
                "Audio capture returned empty or invalid audio data."
            )

        transcription = self.recognition_provider.transcribe(
            audio_data,
            self.sample_rate,
        )

        if not isinstance(transcription, str):
            raise RuntimeError(
                "Speech recognition returned an invalid transcription."
            )

        return transcription.strip()
