
from __future__ import annotations

from app.automation.application_discovery import (
    DiscoveredApplication,
    WindowsApplicationDiscovery,
)


class ApplicationIndex:
    """Maintain a searchable in-memory index of discovered applications."""

    def __init__(
        self,
        discovery: WindowsApplicationDiscovery,
    ) -> None:
        self._discovery = discovery
        self._applications: dict[str, DiscoveredApplication] = {}

    @staticmethod
    def _normalize(name: str) -> str:
        return " ".join(name.strip().casefold().split())

    def refresh(self) -> int:
        """Refresh the index using the discovery component."""

        discovered = self._discovery.discover()
        updated: dict[str, DiscoveredApplication] = {}

        for application in discovered:
            key = self._normalize(application.display_name)

            if not key:
                continue

            if key not in updated:
                updated[key] = application

        self._applications = updated
        return len(self._applications)

    def resolve(self, name: str) -> DiscoveredApplication | None:
        """Find a discovered application by its display name."""

        if not isinstance(name, str):
            return None

        key = self._normalize(name)

        if not key:
            return None

        return self._applications.get(key)

    def list_applications(
        self,
    ) -> tuple[DiscoveredApplication, ...]:
        """Return all indexed applications in alphabetical order."""

        return tuple(
            self._applications[key]
            for key in sorted(self._applications)
        )

    def clear(self) -> None:
        """Clear the current application index."""

        self._applications.clear()
