from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import parse_qs, urlsplit

from app.automation.command_router import NaturalLanguageCommandRouter
from app.automation.executor import CommandExecutor
from app.automation.models import ActionRequest, ActionResult
from app.core.assistant import FridayAssistant
from app.voice.base import SpeechSynthesisProvider, VoiceDescriptor
from app.voice.speech_to_text import SpeechToTextService


@dataclass(frozen=True, slots=True)
class VoiceAssistantResult:
    """Structured result produced by one voice interaction."""

    recognized_text: str
    response_text: str
    interaction_type: Literal["automation", "conversation"]
    action_result: ActionResult | None = None


class VoiceAssistantService:
    """Coordinate speech recognition, automation, AI, and speech output."""

    def __init__(
        self,
        speech_to_text: SpeechToTextService,
        speech_synthesis: SpeechSynthesisProvider,
        assistant: FridayAssistant,
        command_router: NaturalLanguageCommandRouter,
        command_executor: CommandExecutor,
    ) -> None:
        self._speech_to_text = speech_to_text
        self._speech_synthesis = speech_synthesis
        self._assistant = assistant
        self._command_router = command_router
        self._command_executor = command_executor

    @property
    def speech_to_text(self) -> SpeechToTextService:
        return self._speech_to_text

    @property
    def speech_synthesis(self) -> SpeechSynthesisProvider:
        return self._speech_synthesis

    def stop(self) -> None:
        """Stop speech synthesis and release voice output resources."""

        self._speech_synthesis.stop()

    def list_voices(self) -> list[VoiceDescriptor]:
        """Return installed TTS voices from the active synthesis provider."""
        list_fn = getattr(self._speech_synthesis, "list_voices", None)
        if callable(list_fn):
            return list_fn()
        return []

    def configure_synthesis(
        self,
        *,
        rate: int | None = None,
        volume: float | None = None,
        voice_id: str | None = None,
        language: str | None = None,
    ) -> None:
        """Apply voice synthesis settings at runtime."""
        configure_fn = getattr(self._speech_synthesis, "configure", None)
        if callable(configure_fn):
            configure_fn(
                rate=rate,
                volume=volume,
                voice_id=voice_id,
                language=language,
            )

    def speak_text(
        self,
        text: str,
        *,
        word_callback: Callable[[str], None] | None = None,
        stop_event: threading.Event | None = None,
    ) -> None:
        """Speak text aloud using optional word progress and stop callbacks."""
        try:
            self._speech_synthesis.speak(
                text,
                word_callback=word_callback,
                stop_event=stop_event,
            )
        except TypeError:
            self._speech_synthesis.speak(text)

    @staticmethod
    def _get_action_target(request: ActionRequest) -> str:
        """Convert an automation request into a human-friendly target name."""

        if request.action == "website.open":
            url = request.parameters.get("url", "")

            if isinstance(url, str):
                parsed = urlsplit(url)
                hostname = (parsed.hostname or "").removeprefix("www.")
                query_params = parse_qs(parsed.query)

                if hostname.lower() == "google.com" and "q" in query_params:
                    query = query_params["q"][0].strip()
                    if query:
                        return f"Google search for {query}"

                if hostname.lower() == "youtube.com" and "search_query" in query_params:
                    query = query_params["search_query"][0].strip()
                    if query:
                        return f"YouTube search for {query}"

                if hostname:
                    known_names = {
                        "youtube.com": "YouTube",
                        "google.com": "Google",
                        "web.whatsapp.com": "WhatsApp",
                        "open.spotify.com": "Spotify",
                    }

                    return known_names.get(
                        hostname.lower(),
                        hostname.split(".")[0].replace("-", " ").title(),
                    )

        if request.action == "application.open":
            app_id = request.parameters.get("app_id", "")

            if isinstance(app_id, str) and app_id.strip():
                return (
                    app_id.replace("_", " ")
                    .replace("-", " ")
                    .strip()
                    .title()
                )

        return "the requested item"

    @classmethod
    def _get_automation_response(
        cls,
        request: ActionRequest,
        result: ActionResult,
    ) -> str:
        """Build a short spoken response without exposing technical details."""

        target = cls._get_action_target(request)

        if result.success:
            return f"Opening {target}."

        return f"I couldn't open {target}."

    def listen_once(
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
        """Listen using VAD and return trimmed recognized text."""
        listen_smart = getattr(self._speech_to_text, "listen_smart", None)
        if callable(listen_smart):
            recognized = listen_smart(
                max_duration_seconds=max_duration_seconds,
                silence_duration_seconds=silence_duration_seconds,
                initial_wait_seconds=initial_wait_seconds,
                silence_threshold=silence_threshold,
                stop_event=stop_event,
                level_callback=level_callback,
                speech_started_callback=speech_started_callback,
            )
        else:
            recognized = self._speech_to_text.listen(
                duration_seconds=min(5.0, max_duration_seconds)
            )

        if not isinstance(recognized, str):
            raise TypeError("Speech recognition must return text.")

        return recognized.strip()

    def process_recognized_text(
        self,
        recognized_text: str,
        *,
        system_prompt: str | None = None,
    ) -> VoiceAssistantResult:
        """Route recognized speech through command automation or AI."""
        if not isinstance(recognized_text, str):
            raise TypeError("Speech recognition must return text.")

        clean_text = recognized_text.strip()
        if not clean_text:
            return VoiceAssistantResult(
                recognized_text="",
                response_text="",
                interaction_type="conversation",
            )

        action_request = self._command_router.route(clean_text)

        if action_request is not None:
            action_result = self._command_executor.execute(action_request)
            response_text = self._get_automation_response(
                action_request,
                action_result,
            )
            conv_mgr = getattr(self._assistant, "conversation_manager", None)
            if conv_mgr is not None:
                try:
                    conv_mgr.add_user_message(clean_text)
                    conv_mgr.add_assistant_message(response_text)
                except Exception:
                    pass

            return VoiceAssistantResult(
                recognized_text=clean_text,
                response_text=response_text,
                interaction_type="automation",
                action_result=action_result,
            )

        if system_prompt is not None:
            response_text = self._assistant.respond(
                clean_text,
                system_prompt=system_prompt,
            )
        else:
            response_text = self._assistant.respond(clean_text)

        return VoiceAssistantResult(
            recognized_text=clean_text,
            response_text=response_text,
            interaction_type="conversation",
        )

    def listen_and_respond(
        self,
        duration_seconds: float = 5.0,
    ) -> VoiceAssistantResult:
        """Listen once, process the recognized text, and speak the response."""

        if (
            isinstance(duration_seconds, bool)
            or not isinstance(duration_seconds, (int, float))
            or duration_seconds <= 0
        ):
            raise ValueError("Listening duration must be positive.")

        recognized_text = self._speech_to_text.listen(
            duration_seconds=duration_seconds
        )

        if not isinstance(recognized_text, str):
            raise TypeError("Speech recognition must return text.")

        recognized_text = recognized_text.strip()

        if not recognized_text:
            return VoiceAssistantResult(
                recognized_text="",
                response_text="",
                interaction_type="conversation",
            )

        action_request = self._command_router.route(recognized_text)

        if action_request is not None:
            action_result = self._command_executor.execute(action_request)

            response_text = self._get_automation_response(
                action_request,
                action_result,
            )

            self._speech_synthesis.speak(response_text)

            return VoiceAssistantResult(
                recognized_text=recognized_text,
                response_text=response_text,
                interaction_type="automation",
                action_result=action_result,
            )

        response_text = self._assistant.respond(recognized_text)

        self._speech_synthesis.speak(response_text)

        return VoiceAssistantResult(
            recognized_text=recognized_text,
            response_text=response_text,
            interaction_type="conversation",
        )
