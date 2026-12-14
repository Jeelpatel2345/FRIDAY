
from __future__ import annotations

import re
from urllib.parse import quote_plus

from app.automation.application_registry import ApplicationRegistry
from app.automation.models import ActionRequest


class NaturalLanguageCommandRouter:
    """Convert natural-language and recognized speech into safe actions."""

    WEBSITE_ALIASES: dict[str, str] = {
        "youtube": "https://www.youtube.com",
        "yt": "https://www.youtube.com",
        "google": "https://www.google.com",
        "instagram": "https://www.instagram.com",
        "insta": "https://www.instagram.com",
        "whatsapp": "https://web.whatsapp.com",
        "whatsapp web": "https://web.whatsapp.com",
    }

    LEADING_FILLERS = {
        "yeah",
        "yep",
        "yes",
        "okay",
        "ok",
        "hey",
        "hello",
        "hi",
        "please",
        "friday",
    }

    POLITE_PREFIXES = (
        "can you ",
        "could you ",
        "would you ",
        "will you ",
    )

    OPEN_VERBS = (
        "open",
        "launch",
        "start",
        "run",
    )

    WEBSITE_VERBS = (
        "go to",
        "go",
        "visit",
        "browse",
        "navigate to",
    )

    YOUTUBE_SEARCH_PREFIXES = (
        "search youtube for ",
        "search on youtube for ",
        "youtube search ",
        "search youtube ",
    )

    GOOGLE_SEARCH_PREFIXES = (
        "search google for ",
        "search on google for ",
        "search the web for ",
        "search for ",
        "google search ",
        "google ",
        "search ",
    )

    BLOCKED_APP_TARGETS: frozenset[str] = frozenset({
        "cmd",
        "cmd.exe",
        "command prompt",
        "powershell",
        "powershell.exe",
        "windows powershell",
        "pwsh",
        "pwsh.exe",
        "wscript",
        "cscript",
        "mshta",
        "rundll32",
        "regsvr32",
        "regedit",
        "registry editor",
        "diskpart",
        "taskkill",
    })

    def __init__(
        self,
        application_registry: ApplicationRegistry,
    ) -> None:
        self._application_registry = application_registry

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize punctuation and spacing in recognized speech."""

        normalized = text.strip().casefold()
        normalized = normalized.replace("’", "'")
        normalized = re.sub(r"[.!?,;:]+", " ", normalized)
        normalized = re.sub(r"\s+", " ", normalized)

        return normalized.strip()

    def _remove_leading_fillers(self, text: str) -> str:
        """Remove repeated conversational and wake-word prefixes."""

        text = text.strip()

        changed = True

        while changed:
            changed = False

            # Remove polite multi-word prefixes.
            for prefix in self.POLITE_PREFIXES:
                if text.startswith(prefix):
                    text = text[len(prefix):].strip()
                    changed = True
                    break

            if changed:
                continue

            # Remove conversational fillers and wake words.
            words = text.split()

            if words and words[0] in self.LEADING_FILLERS:
                words.pop(0)
                text = " ".join(words).strip()
                changed = True

        return text

    @staticmethod
    def _clean_target(target: str) -> str:
        """Remove harmless filler words around a requested target."""

        target = target.strip()

        target = re.sub(
            r"^(the|a|an)\s+",
            "",
            target,
        )

        # Handle speech such as "open up Instagram".
        target = re.sub(
            r"^up\s+",
            "",
            target,
        )

        target = re.sub(
            r"\s+(please|now|for me|right now)$",
            "",
            target,
        )

        return target.strip()

    def _extract_target(
        self,
        message: str,
    ) -> tuple[str, str] | None:
        """Extract an application or website request."""

        if not isinstance(message, str):
            return None

        raw_message = message.strip()
        normalized = self._normalize(message)
        normalized = self._remove_leading_fillers(normalized)

        if not normalized:
            return None

        # Direct website names: "YouTube", "Instagram please".
        direct_target = self._clean_target(normalized)

        if direct_target in self.WEBSITE_ALIASES:
            return "website", direct_target

        # Open commands: "open Instagram", "open up Instagram".
        for verb in self.OPEN_VERBS:
            prefix = f"{verb} "

            if normalized.startswith(prefix):
                if any(token in raw_message for token in ("&&", "||", ";", "|", "`", "$(", "<", ">")):
                    return None

                target = normalized[len(prefix):]
                target = self._clean_target(target)

                if target:
                    return "open", target

        # Website commands: "visit Instagram", "go to YouTube".
        for verb in self.WEBSITE_VERBS:
            prefix = f"{verb} "

            if normalized.startswith(prefix):
                target = normalized[len(prefix):]
                target = self._clean_target(target)

                if target:
                    return "website", target

        # Safe web search commands: "search for Python tutorials".
        for prefix in self.YOUTUBE_SEARCH_PREFIXES:
            if normalized.startswith(prefix):
                query = self._clean_target(normalized[len(prefix):])
                if query:
                    return "search_youtube", query

        for prefix in self.GOOGLE_SEARCH_PREFIXES:
            if normalized.startswith(prefix):
                query = self._clean_target(normalized[len(prefix):])
                if query:
                    return "search_google", query

        return None

    def route(self, message: str) -> ActionRequest | None:
        """Return a safe action request for recognized commands."""

        extracted = self._extract_target(message)

        if extracted is None:
            return None

        command_type, target = extracted

        if command_type == "search_google":
            encoded = quote_plus(target)
            return ActionRequest(
                action="website.open",
                parameters={"url": f"https://www.google.com/search?q={encoded}"},
            )

        if command_type == "search_youtube":
            encoded = quote_plus(target)
            return ActionRequest(
                action="website.open",
                parameters={"url": f"https://www.youtube.com/results?search_query={encoded}"},
            )

        # Known website aliases use the approved website launcher.
        website_url = self.WEBSITE_ALIASES.get(target)

        if website_url is not None:
            return ActionRequest(
                action="website.open",
                parameters={"url": website_url},
            )

        # Other application names use the hybrid application launcher.
        if command_type == "open":
            if target.casefold() in self.BLOCKED_APP_TARGETS:
                return None

            application = self._application_registry.resolve(target)

            app_id = (
                application.app_id
                if application is not None
                else target
            )

            return ActionRequest(
                action="application.open",
                parameters={"app_id": app_id},
            )

        return None
