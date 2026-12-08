
import json
from pathlib import Path
from typing import Any, Callable

from app.voice.base import SpeechRecognitionProvider


class VoskSpeechRecognitionProvider(SpeechRecognitionProvider):
    """Offline speech recognition powered by Vosk."""

    def __init__(
        self,
        model_path: str,
        model: Any | None = None,
        recognizer_factory: Callable | None = None,
    ) -> None:
        if not isinstance(model_path, str) or not model_path.strip():
            raise ValueError("Vosk model path is required.")

        self.model_path = Path(model_path.strip())

        if model is None:
            if not self.model_path.is_dir():
                raise ValueError(
                    f"Vosk model directory does not exist: {self.model_path}"
                )

            try:
                from vosk import KaldiRecognizer, Model

                model = Model(str(self.model_path))

                if recognizer_factory is None:
                    recognizer_factory = KaldiRecognizer

            except ImportError as error:
                raise RuntimeError(
                    "Vosk is not installed. Install it with "
                    "'python -m pip install vosk'."
                ) from error
            except Exception as error:
                raise RuntimeError(
                    "Unable to load the Vosk speech recognition model."
                ) from error

        elif recognizer_factory is None:
            try:
                from vosk import KaldiRecognizer

                recognizer_factory = KaldiRecognizer
            except ImportError as error:
                raise RuntimeError(
                    "Vosk is not installed. Install it with "
                    "'python -m pip install vosk'."
                ) from error

        if not callable(recognizer_factory):
            raise TypeError("Recognizer factory must be callable.")

        self.model = model
        self.recognizer_factory = recognizer_factory

    def transcribe(
        self,
        audio_data: bytes,
        sample_rate: int,
    ) -> str:
        """Convert raw PCM audio bytes into recognized text."""

        if not isinstance(audio_data, bytes) or not audio_data:
            raise ValueError("Audio data must be non-empty bytes.")

        if (
            isinstance(sample_rate, bool)
            or not isinstance(sample_rate, int)
            or sample_rate <= 0
        ):
            raise ValueError(
                "Sample rate must be a positive integer."
            )

        try:
            recognizer = self.recognizer_factory(
                self.model,
                sample_rate,
            )

            recognizer.AcceptWaveform(audio_data)
            raw_result = recognizer.FinalResult()

            result = json.loads(raw_result)

            if not isinstance(result, dict):
                raise RuntimeError(
                    "Vosk returned an invalid response structure."
                )

            text = result.get("text", "")

            if not isinstance(text, str):
                raise RuntimeError(
                    "Vosk returned an invalid transcription."
                )

            return text.strip()

        except RuntimeError:
            raise
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise RuntimeError(
                "Vosk returned an invalid recognition response."
            ) from error
        except Exception as error:
            raise RuntimeError(
                "Offline speech recognition failed."
            ) from error
