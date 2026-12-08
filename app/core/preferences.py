from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from app.core.config import AppConfig, settings
from app.memory.settings_store import SettingsStore


@dataclass(slots=True)
class AssistantPreferences:
    """User-configurable FRIDAY assistant, voice, and UI preferences."""

    assistant_name: str = "FRIDAY"
    persona: str = "Personal Assistant"
    tone: str = "Friendly"
    language: str = "en-IN"
    voice_id: str | None = None
    voice_rate: int = 175
    voice_volume: float = 1.0
    voice_auto_speak: bool = True
    voice_continuous_listening: bool = False
    voice_silence_duration: float = 1.2
    voice_silence_threshold: float = 0.015
    voice_input_device: int | None = None
    ui_particles_enabled: bool = True
    ui_glow_intensity: int = 85

    @classmethod
    def from_config(cls, config: AppConfig = settings) -> AssistantPreferences:
        return cls(
            assistant_name=config.APP_NAME,
            language=config.VOICE_LANGUAGE,
            voice_id=config.VOICE_ID,
            voice_rate=config.VOICE_RATE,
            voice_volume=config.VOICE_VOLUME,
            voice_silence_duration=config.VOICE_SILENCE_DURATION,
            voice_silence_threshold=config.VOICE_SILENCE_THRESHOLD,
        )


class PreferencesManager:
    """Load, validate, persist, and apply FRIDAY preferences."""

    SETTINGS_KEY = "assistant_preferences"

    def __init__(
        self,
        settings_store: SettingsStore | None = None,
        config: AppConfig = settings,
    ) -> None:
        self._settings_store = settings_store
        self._config = config

    def load(self) -> AssistantPreferences:
        """Load persisted preferences from SettingsStore, falling back to config."""
        prefs = AssistantPreferences.from_config(self._config)
        if self._settings_store is None:
            return prefs

        try:
            saved = self._settings_store.get(self.SETTINGS_KEY)
        except Exception:
            return prefs

        if not isinstance(saved, dict):
            return prefs

        return self._merge_dict(prefs, saved)

    def save(self, prefs: AssistantPreferences) -> AssistantPreferences:
        """Validate and persist preferences into SettingsStore."""
        validated = self._validate(prefs)
        if self._settings_store is not None:
            self._settings_store.set(self.SETTINGS_KEY, asdict(validated))
        return validated

    @staticmethod
    def _validate(prefs: AssistantPreferences) -> AssistantPreferences:
        name = prefs.assistant_name.strip() if isinstance(prefs.assistant_name, str) else ""
        if not name:
            name = "FRIDAY"

        persona = prefs.persona.strip() if isinstance(prefs.persona, str) and prefs.persona.strip() else "Personal Assistant"
        tone = prefs.tone if prefs.tone in {"Friendly", "Professional", "Formal"} else "Friendly"
        language = prefs.language.strip() if isinstance(prefs.language, str) and prefs.language.strip() else "en-IN"

        voice_id = prefs.voice_id.strip() if isinstance(prefs.voice_id, str) and prefs.voice_id.strip() else None

        rate = int(prefs.voice_rate)
        rate = max(90, min(300, rate))

        volume = max(0.0, min(1.0, float(prefs.voice_volume)))
        silence_duration = max(0.4, min(4.0, float(prefs.voice_silence_duration)))
        silence_threshold = max(0.003, min(0.15, float(prefs.voice_silence_threshold)))
        glow_intensity = max(20, min(100, int(prefs.ui_glow_intensity)))

        input_device = prefs.voice_input_device
        if input_device is not None:
            try:
                input_device = int(input_device)
                if input_device < 0:
                    input_device = None
            except (TypeError, ValueError):
                input_device = None

        return AssistantPreferences(
            assistant_name=name,
            persona=persona,
            tone=tone,
            language=language,
            voice_id=voice_id,
            voice_rate=rate,
            voice_volume=volume,
            voice_auto_speak=bool(prefs.voice_auto_speak),
            voice_continuous_listening=bool(prefs.voice_continuous_listening),
            voice_silence_duration=silence_duration,
            voice_silence_threshold=silence_threshold,
            voice_input_device=input_device,
            ui_particles_enabled=bool(prefs.ui_particles_enabled),
            ui_glow_intensity=glow_intensity,
        )

    @classmethod
    def _merge_dict(
        cls,
        base: AssistantPreferences,
        raw: dict[str, Any],
    ) -> AssistantPreferences:
        merged = AssistantPreferences(
            assistant_name=raw.get("assistant_name", base.assistant_name),
            persona=raw.get("persona", base.persona),
            tone=raw.get("tone", base.tone),
            language=raw.get("language", base.language),
            voice_id=raw.get("voice_id", base.voice_id),
            voice_rate=raw.get("voice_rate", base.voice_rate),
            voice_volume=raw.get("voice_volume", base.voice_volume),
            voice_auto_speak=raw.get("voice_auto_speak", base.voice_auto_speak),
            voice_continuous_listening=raw.get(
                "voice_continuous_listening", base.voice_continuous_listening
            ),
            voice_silence_duration=raw.get(
                "voice_silence_duration", base.voice_silence_duration
            ),
            voice_silence_threshold=raw.get(
                "voice_silence_threshold", base.voice_silence_threshold
            ),
            voice_input_device=raw.get("voice_input_device", base.voice_input_device),
            ui_particles_enabled=raw.get("ui_particles_enabled", base.ui_particles_enabled),
            ui_glow_intensity=raw.get("ui_glow_intensity", base.ui_glow_intensity),
        )
        return cls._validate(merged)

    @staticmethod
    def apply_to_services(
        prefs: AssistantPreferences,
        *,
        assistant: Any = None,
        voice_assistant: Any = None,
    ) -> None:
        """Apply loaded or updated preferences to live FRIDAY services."""
        if assistant is not None and callable(getattr(assistant, "configure_personalization", None)):
            assistant.configure_personalization(
                name=prefs.assistant_name,
                persona=prefs.persona,
                tone=prefs.tone,
                language=prefs.language,
            )

        if voice_assistant is not None:
            configure_synthesis = getattr(voice_assistant, "configure_synthesis", None)
            if callable(configure_synthesis):
                configure_synthesis(
                    rate=prefs.voice_rate,
                    volume=prefs.voice_volume,
                    voice_id=prefs.voice_id,
                    language=prefs.language,
                )

            stt = getattr(voice_assistant, "speech_to_text", None)
            audio_capture = getattr(stt, "audio_capture", None)
            set_device = getattr(audio_capture, "set_device", None)
            if callable(set_device):
                set_device(prefs.voice_input_device)
