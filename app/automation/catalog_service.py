
from __future__ import annotations

from app.automation.application_index import ApplicationIndex
from app.automation.application_registry import (
    ApplicationDefinition,
    ApplicationRegistry,
)
from app.automation.application_resolver import ApplicationResolver
from app.automation.application_discovery import DiscoveredApplication


ResolvedApplication = ApplicationDefinition | DiscoveredApplication


class ApplicationCatalogService:
    """Expose the application catalogue to FRIDAY's other services."""

    def __init__(
        self,
        registry: ApplicationRegistry,
        index: ApplicationIndex | None = None,
        resolver: ApplicationResolver | None = None,
    ) -> None:
        self._registry = registry
        self._index = index
        self._resolver = resolver

    def refresh(self) -> int:
        """Force an immediate refresh of discovered applications."""

        if self._resolver is None:
            return 0

        return self._resolver.refresh()

    def refresh_if_stale(self) -> int:
        """Refresh the discovered catalogue when its interval expires."""

        if self._resolver is None:
            return 0

        return self._resolver.refresh_if_stale()

    def resolve(self, name: str) -> ResolvedApplication | None:
        """Resolve an application using the shared resolver."""

        if self._resolver is not None:
            return self._resolver.resolve(name)

        if not isinstance(name, str) or not name.strip():
            return None

        return self._registry.resolve(name)

    def list_applications(
        self,
    ) -> tuple[DiscoveredApplication, ...]:
        """Return the currently discovered applications."""

        if self._index is None:
            return ()

        return self._index.list_applications()
