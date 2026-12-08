from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VoiceDescriptor:
    """Metadata describing an installed text-to-speech voice."""

    voice_id: str
    name: str
    gender: str = "unknown"
    languages: tuple[str, ...] = ()


class SpeechRecognitionProvider(ABC):

    @abstractmethod
    def transcribe(self, audio_data: bytes, sample_rate: int) -> str:
        raise NotImplementedError


class SpeechSynthesisProvider(ABC):

    @abstractmethod
    def speak(self, text: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def stop(self) -> None:
        raise NotImplementedError

    def list_voices(self) -> list[VoiceDescriptor]:
        """Return installed voices if the provider supports discovery."""
        return []

    def configure(
        self,
        *,
        rate: int | None = None,
        volume: float | None = None,
        voice_id: str | None = None,
        language: str | None = None,
    ) -> None:
        """Optionally update speech synthesis settings at runtime."""
        return None
