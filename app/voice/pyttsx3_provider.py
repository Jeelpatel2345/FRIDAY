from __future__ import annotations

import logging
import re
import threading
from collections.abc import Callable
from typing import Any

from app.voice.base import SpeechSynthesisProvider, VoiceDescriptor

logger = logging.getLogger(__name__)

_FEMALE_NAME_HINTS = (
    "zira",
    "heera",
    "hazel",
    "susan",
    "aria",
    "jenny",
    "sonia",
    "libby",
    "eva",
    "kate",
    "samantha",
    "victoria",
    "karen",
    "moira",
    "tessa",
    "veena",
    "female",
    "woman",
)

_MALE_NAME_HINTS = (
    "david",
    "ravi",
    "mark",
    "george",
    "richard",
    "daniel",
    "alex",
    "fred",
    "male",
)


def _infer_gender(raw_voice: Any) -> str:
    """Infer voice gender from metadata or known voice names."""

    gender = getattr(raw_voice, "gender", None)
    if isinstance(gender, str):
        normalized = gender.strip().lower()
        if normalized in {"female", "male"}:
            return normalized

    name = str(getattr(raw_voice, "name", "") or "").lower()
    voice_id = str(getattr(raw_voice, "id", "") or "").lower()
    combined = f"{name} {voice_id}"

    if any(hint in combined for hint in _FEMALE_NAME_HINTS):
        return "female"
    if any(hint in combined for hint in _MALE_NAME_HINTS):
        return "male"
    return "unknown"


def _normalize_languages(raw_voice: Any) -> tuple[str, ...]:
    languages = getattr(raw_voice, "languages", None) or ()
    result: list[str] = []
    for item in languages:
        if isinstance(item, bytes):
            decoded = item.decode("utf-8", errors="ignore").strip("\x00 ")
        else:
            decoded = str(item).strip()
        if decoded:
            result.append(decoded)
    return tuple(result)


def _split_sentences(text: str) -> list[str]:
    """Split text into natural spoken chunks for responsive interruption."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks = [part.strip() for part in parts if part.strip()]
    return chunks or [text.strip()]


class Pyttsx3Provider(SpeechSynthesisProvider):
    """Offline text-to-speech provider powered by pyttsx3."""

    def __init__(
        self,
        rate: int = 175,
        volume: float = 1.0,
        voice_id: str | None = None,
        engine: Any | None = None,
        gender_preference: str = "female",
        language: str | None = None,
    ) -> None:
        if isinstance(rate, bool) or not isinstance(rate, int) or rate <= 0:
            raise ValueError("Speech rate must be a positive integer.")

        if (
            isinstance(volume, bool)
            or not isinstance(volume, (int, float))
            or not 0.0 <= volume <= 1.0
        ):
            raise ValueError("Volume must be between 0.0 and 1.0.")

        if voice_id is not None:
            if not isinstance(voice_id, str) or not voice_id.strip():
                raise ValueError("Voice ID cannot be empty.")
            voice_id = voice_id.strip()

        self._injected_engine = engine is not None

        if engine is None:
            try:
                import pyttsx3

                engine = pyttsx3.init()
            except ImportError as error:
                raise RuntimeError(
                    "pyttsx3 is not installed. Install it with "
                    "'python -m pip install pyttsx3'."
                ) from error
            except Exception as error:
                raise RuntimeError(
                    "Unable to initialize the offline speech engine."
                ) from error

        self.engine = engine
        self.rate = rate
        self.volume = float(volume)
        self.gender_preference = (
            gender_preference.strip().lower()
            if isinstance(gender_preference, str) and gender_preference.strip()
            else "female"
        )
        self.language = (
            language.strip()
            if isinstance(language, str) and language.strip()
            else None
        )
        self.voice_id: str | None = None
        self._voices_cache: list[VoiceDescriptor] = []
        self._speak_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._active_engine: Any | None = None

        self._voices_cache = self._discover_voices()
        resolved_voice = self._resolve_voice_id(voice_id)

        try:
            self.engine.setProperty("rate", self.rate)
            self.engine.setProperty("volume", self.volume)

            if resolved_voice is not None:
                self.engine.setProperty("voice", resolved_voice)
                self.voice_id = resolved_voice

        except Exception as error:
            raise RuntimeError(
                "Unable to configure the offline speech engine."
            ) from error

    def _discover_voices(self) -> list[VoiceDescriptor]:
        get_prop = getattr(self.engine, "getProperty", None)
        if not callable(get_prop):
            return []

        try:
            raw_voices = get_prop("voices") or []
        except Exception:
            logger.warning("Unable to enumerate installed speech voices.", exc_info=True)
            return []

        descriptors: list[VoiceDescriptor] = []
        for raw in raw_voices:
            vid = getattr(raw, "id", None)
            if not isinstance(vid, str) or not vid.strip():
                continue
            name = str(getattr(raw, "name", None) or vid).strip()
            descriptors.append(
                VoiceDescriptor(
                    voice_id=vid.strip(),
                    name=name,
                    gender=_infer_gender(raw),
                    languages=_normalize_languages(raw),
                )
            )
        return descriptors

    def _resolve_voice_id(self, requested_voice_id: str | None) -> str | None:
        voices = self._voices_cache

        if not voices:
            return requested_voice_id

        if requested_voice_id is not None:
            for voice in voices:
                if voice.voice_id == requested_voice_id:
                    return voice.voice_id
            logger.warning(
                "Requested voice '%s' was not found; selecting fallback voice.",
                requested_voice_id,
            )

        return self.select_preferred_voice_id(
            voices=voices,
            gender_preference=self.gender_preference,
            language=self.language,
        )

    @staticmethod
    def select_preferred_voice_id(
        voices: list[VoiceDescriptor],
        gender_preference: str = "female",
        language: str | None = None,
    ) -> str | None:
        """Pick the best matching installed voice (preferring female voices)."""

        if not voices:
            return None

        desired_gender = (gender_preference or "female").strip().lower()
        desired_lang = (language or "").strip().lower()
        lang_prefix = desired_lang.split("-")[0] if desired_lang else ""

        def score(voice: VoiceDescriptor) -> tuple[int, int, int]:
            gender_score = 1 if voice.gender == desired_gender else 0
            exact_lang = 0
            prefix_lang = 0
            for lang in voice.languages:
                low = lang.lower().replace("_", "-")
                if desired_lang and low == desired_lang:
                    exact_lang = 1
                if lang_prefix and low.startswith(lang_prefix):
                    prefix_lang = 1
            return (gender_score, exact_lang, prefix_lang)

        best = max(voices, key=score)
        return best.voice_id

    def list_voices(self) -> list[VoiceDescriptor]:
        """Return discovered installed voices."""
        if not self._voices_cache:
            self._voices_cache = self._discover_voices()
        return list(self._voices_cache)

    def get_current_voice(self) -> VoiceDescriptor | None:
        """Return the active voice descriptor if available."""
        for voice in self.list_voices():
            if voice.voice_id == self.voice_id:
                return voice
        return None

    def configure(
        self,
        *,
        rate: int | None = None,
        volume: float | None = None,
        voice_id: str | None = None,
        language: str | None = None,
    ) -> None:
        """Update rate, volume, language, and voice selection."""

        if rate is not None:
            if isinstance(rate, bool) or not isinstance(rate, int) or rate <= 0:
                raise ValueError("Speech rate must be a positive integer.")
            self.rate = rate
            self.engine.setProperty("rate", self.rate)

        if volume is not None:
            if (
                isinstance(volume, bool)
                or not isinstance(volume, (int, float))
                or not 0.0 <= volume <= 1.0
            ):
                raise ValueError("Volume must be between 0.0 and 1.0.")
            self.volume = float(volume)
            self.engine.setProperty("volume", self.volume)

        if language is not None:
            self.language = language.strip() or None

        if voice_id is not None:
            if not isinstance(voice_id, str) or not voice_id.strip():
                raise ValueError("Voice ID cannot be empty.")
            resolved = self._resolve_voice_id(voice_id.strip())
            if resolved is not None:
                self.engine.setProperty("voice", resolved)
                self.voice_id = resolved
        elif language is not None and self._voices_cache and self.voice_id is None:
            resolved = self._resolve_voice_id(None)
            if resolved is not None:
                self.engine.setProperty("voice", resolved)
                self.voice_id = resolved

    def speak(
        self,
        text: str,
        word_callback: Callable[[str], None] | None = None,
        stop_event: threading.Event | None = None,
    ) -> None:
        """Speak text using the local speech engine."""

        if not isinstance(text, str) or not text.strip():
            raise ValueError("Speech text cannot be empty.")

        clean_text = text.strip()

        if self._injected_engine:
            try:
                self.engine.say(clean_text)
                self.engine.runAndWait()
            except Exception as error:
                raise RuntimeError(
                    "Offline speech playback failed."
                ) from error
            return

        with self._speak_lock:
            self._stop_event.clear()
            com_initialized = False
            speech_engine = None
            try:
                import pyttsx3

                try:
                    import pythoncom

                    pythoncom.CoInitialize()
                    com_initialized = True
                except ImportError:
                    pass

                speech_engine = pyttsx3.Engine(driverName=None, debug=False)
                self._active_engine = speech_engine
                speech_engine.setProperty("rate", self.rate)
                speech_engine.setProperty("volume", self.volume)
                if self.voice_id is not None:
                    try:
                        speech_engine.setProperty("voice", self.voice_id)
                    except Exception:
                        logger.warning(
                            "Could not apply voice '%s' on playback thread; using engine default.",
                            self.voice_id,
                        )

                if word_callback is not None:
                    def _on_word(name=None, location=None, length=None):
                        if name and not self._should_stop(stop_event):
                            try:
                                word_callback(str(name))
                            except Exception:
                                pass

                    speech_engine.connect("started-word", _on_word)

                for chunk in _split_sentences(clean_text):
                    if self._should_stop(stop_event):
                        break
                    speech_engine.say(chunk)
                    speech_engine.runAndWait()

            except RuntimeError:
                raise
            except Exception as error:
                if self._should_stop(stop_event):
                    return
                raise RuntimeError(
                    "Offline speech playback failed."
                ) from error
            finally:
                self._active_engine = None
                if speech_engine is not None:
                    try:
                        driver = getattr(getattr(speech_engine, "proxy", None), "_driver", None)
                        if driver is not None and hasattr(driver, "destroy"):
                            driver.destroy()
                    except Exception:
                        pass
                if com_initialized:
                    try:
                        import pythoncom

                        pythoncom.CoUninitialize()
                    except Exception:
                        pass

    def _should_stop(self, external_stop: threading.Event | None) -> bool:
        return self._stop_event.is_set() or (
            external_stop is not None and external_stop.is_set()
        )

    def stop(self) -> None:
        """Stop current speech playback."""

        self._stop_event.set()
        target = self._active_engine or self.engine

        try:
            target.stop()
        except Exception as error:
            if self._injected_engine:
                raise RuntimeError(
                    "Unable to stop offline speech playback."
                ) from error
            logger.debug("Ignoring cross-thread stop error; stop flag set.", exc_info=True)
