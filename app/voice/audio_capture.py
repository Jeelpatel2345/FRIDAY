from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any



def _compute_rms_level(pcm_bytes: bytes) -> float:
    """Compute normalized RMS amplitude in [0.0, 1.0] for 16-bit PCM audio."""
    if not pcm_bytes:
        return 0.0

    import numpy as np

    samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32)
    if samples.size == 0:
        return 0.0

    rms = float(np.sqrt(np.mean(np.square(samples)))) / 32768.0
    return max(0.0, min(1.0, rms))


class AudioCapture:
    """Capture microphone audio as raw PCM bytes with optional VAD."""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        device: int | None = None,
        audio_module: Any | None = None,
    ) -> None:
        if (
            isinstance(sample_rate, bool)
            or not isinstance(sample_rate, int)
            or sample_rate <= 0
        ):
            raise ValueError(
                "Sample rate must be a positive integer."
            )

        if (
            isinstance(channels, bool)
            or not isinstance(channels, int)
            or channels <= 0
        ):
            raise ValueError(
                "Channels must be a positive integer."
            )

        if device is not None and (
            isinstance(device, bool)
            or not isinstance(device, int)
            or device < 0
        ):
            raise ValueError(
                "Device must be a non-negative integer or None."
            )

        self.sample_rate = sample_rate
        self.channels = channels
        self.device = device
        self._audio_module = audio_module
        self._capture_lock = threading.Lock()

    def _get_audio_module(self):
        """Load sounddevice only when recording is requested."""

        if self._audio_module is not None:
            return self._audio_module

        try:
            import sounddevice

            self._audio_module = sounddevice

        except ImportError as error:
            raise RuntimeError(
                "sounddevice is not installed. Install it with "
                "'python -m pip install sounddevice'."
            ) from error

        return self._audio_module

    def list_input_devices(self) -> list[dict[str, Any]]:
        """Return available microphone input devices."""
        try:
            audio = self._get_audio_module()
            devices = audio.query_devices()
        except Exception:
            return []

        inputs: list[dict[str, Any]] = []
        for idx, dev in enumerate(devices):
            try:
                max_in = int(dev.get("max_input_channels", 0))
            except (AttributeError, TypeError, ValueError):
                max_in = 0
            if max_in > 0:
                inputs.append(
                    {
                        "index": idx,
                        "name": str(dev.get("name", f"Input {idx}")),
                        "channels": max_in,
                    }
                )
        return inputs

    def set_device(self, device: int | None) -> None:
        """Update the configured input device index."""
        if device is not None and (
            isinstance(device, bool)
            or not isinstance(device, int)
            or device < 0
        ):
            raise ValueError(
                "Device must be a non-negative integer or None."
            )
        self.device = device

    @property
    def is_capturing(self) -> bool:
        """Return True while microphone capture is active."""
        return self._capture_lock.locked()

    def record(self, duration_seconds: float = 5.0) -> bytes:
        """Record microphone audio and return raw PCM bytes."""

        if (
            isinstance(duration_seconds, bool)
            or not isinstance(duration_seconds, (int, float))
            or not math.isfinite(duration_seconds)
            or duration_seconds <= 0
        ):
            raise ValueError(
                "Recording duration must be a positive finite number."
            )

        frames = round(duration_seconds * self.sample_rate)

        if frames <= 0:
            raise ValueError(
                "Recording duration is too short."
            )

        if not self._capture_lock.acquire(blocking=False):
            raise RuntimeError("Microphone capture is already active.")

        try:
            audio = self._get_audio_module()

            recording = audio.rec(
                frames,
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
                device=self.device,
            )

            audio.wait()

            to_bytes = getattr(recording, "tobytes", None)

            if not callable(to_bytes):
                raise RuntimeError(
                    "Audio device returned an invalid recording."
                )

            audio_data = to_bytes()

            if not isinstance(audio_data, bytes) or not audio_data:
                raise RuntimeError(
                    "Microphone returned empty or invalid audio data."
                )

            return audio_data

        except RuntimeError:
            raise

        except Exception as error:
            raise RuntimeError(
                "Microphone audio recording failed."
            ) from error
        finally:
            self._capture_lock.release()

    def record_until_silence(
        self,
        *,
        max_duration_seconds: float = 15.0,
        silence_duration_seconds: float = 1.2,
        initial_wait_seconds: float = 6.0,
        silence_threshold: float = 0.015,
        chunk_duration_seconds: float = 0.05,
        stop_event: threading.Event | None = None,
        level_callback: Callable[[float], None] | None = None,
        speech_started_callback: Callable[[], None] | None = None,
    ) -> bytes:
        """Record audio dynamically using voice-activity and silence detection."""

        for label, value in (
            ("max_duration_seconds", max_duration_seconds),
            ("silence_duration_seconds", silence_duration_seconds),
            ("initial_wait_seconds", initial_wait_seconds),
            ("chunk_duration_seconds", chunk_duration_seconds),
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(f"{label} must be a positive finite number.")

        if (
            isinstance(silence_threshold, bool)
            or not isinstance(silence_threshold, (int, float))
            or not 0.0 <= silence_threshold <= 1.0
        ):
            raise ValueError(
                "silence_threshold must be between 0.0 and 1.0."
            )

        if not self._capture_lock.acquire(blocking=False):
            raise RuntimeError("Microphone capture is already active.")

        try:
            audio = self._get_audio_module()
            raw_stream_cls = getattr(audio, "RawInputStream", None)

            if raw_stream_cls is None:
                # Fallback for simple test doubles without streaming support.
                return self._record_fixed_unlocked(
                    audio,
                    min(5.0, max_duration_seconds),
                )

            chunk_frames = max(160, round(chunk_duration_seconds * self.sample_rate))
            pre_buffer_chunks = max(1, round(0.35 / chunk_duration_seconds))
            pre_speech_buffer: deque[bytes] = deque(maxlen=pre_buffer_chunks)
            captured_chunks: list[bytes] = []

            speech_detected = False
            silence_elapsed = 0.0
            elapsed_audio_seconds = 0.0
            with raw_stream_cls(
                samplerate=self.sample_rate,
                blocksize=chunk_frames,
                channels=self.channels,
                dtype="int16",
                device=self.device,
            ) as stream:
                while True:
                    if stop_event is not None and stop_event.is_set():
                        break

                    elapsed_audio_seconds += chunk_duration_seconds
                    if elapsed_audio_seconds >= max_duration_seconds:
                        break
                    if not speech_detected and elapsed_audio_seconds >= initial_wait_seconds:
                        break

                    raw_data, _overflowed = stream.read(chunk_frames)
                    chunk_bytes = bytes(raw_data)
                    if not chunk_bytes:
                        continue

                    rms = _compute_rms_level(chunk_bytes)
                    if level_callback is not None:
                        try:
                            level_callback(rms)
                        except Exception:
                            pass

                    if rms >= silence_threshold:
                        if not speech_detected:
                            speech_detected = True
                            captured_chunks.extend(pre_speech_buffer)
                            pre_speech_buffer.clear()
                            if speech_started_callback is not None:
                                try:
                                    speech_started_callback()
                                except Exception:
                                    pass
                        silence_elapsed = 0.0
                        captured_chunks.append(chunk_bytes)
                    elif speech_detected:
                        captured_chunks.append(chunk_bytes)
                        silence_elapsed += chunk_duration_seconds
                        if silence_elapsed >= silence_duration_seconds:
                            break
                    else:
                        pre_speech_buffer.append(chunk_bytes)

            return b"".join(captured_chunks)

        except RuntimeError:
            raise
        except Exception as error:
            raise RuntimeError(
                "Microphone audio recording failed."
            ) from error
        finally:
            self._capture_lock.release()

    def _record_fixed_unlocked(self, audio: Any, duration_seconds: float) -> bytes:
        frames = round(duration_seconds * self.sample_rate)
        recording = audio.rec(
            frames,
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="int16",
            device=self.device,
        )
        audio.wait()
        to_bytes = getattr(recording, "tobytes", None)
        if not callable(to_bytes):
            raise RuntimeError("Audio device returned an invalid recording.")
        audio_data = to_bytes()
        if not isinstance(audio_data, bytes) or not audio_data:
            raise RuntimeError(
                "Microphone returned empty or invalid audio data."
            )
        return audio_data
