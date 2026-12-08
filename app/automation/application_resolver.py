
from __future__ import annotations

import math
import time

from collections.abc import Callable
from threading import RLock

from app.automation.application_discovery import (
    DiscoveredApplication,
)
from app.automation.application_index import ApplicationIndex
from app.automation.application_registry import (
    ApplicationDefinition,
    ApplicationRegistry,
)


ResolvedApplication = ApplicationDefinition | DiscoveredApplication


class ApplicationResolver:
    """Thread-safe resolver for manual and discovered applications."""

    def __init__(
        self,
        registry: ApplicationRegistry,
        index: ApplicationIndex,
        *,
        refresh_interval_seconds: float = 300.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if (
            not isinstance(refresh_interval_seconds, (int, float))
            or isinstance(refresh_interval_seconds, bool)
            or not math.isfinite(refresh_interval_seconds)
            or refresh_interval_seconds < 0
        ):
            raise ValueError(
                "Refresh interval must be a finite non-negative number."
            )

        self._registry = registry
        self._index = index
        self._refresh_interval_seconds = float(
            refresh_interval_seconds
        )
        self._clock = clock if clock is not None else time.monotonic
        self._last_refresh: float | None = None
        self._lock = RLock()

    def resolve(self, name: str) -> ResolvedApplication | None:
        """Resolve manually registered applications first."""

        if not isinstance(name, str) or not name.strip():
            return None

        registered = self._registry.resolve(name)

        if registered is not None:
            return registered

        with self._lock:
            self._refresh_if_stale_locked()
            return self._index.resolve(name)

    def refresh(self) -> int:
        """Force an immediate, thread-safe catalogue refresh."""

        with self._lock:
            return self._refresh_locked()

    def refresh_if_stale(self) -> int:
        """Refresh only when the configured interval has elapsed."""

        with self._lock:
            return self._refresh_if_stale_locked()

    def _refresh_if_stale_locked(self) -> int:
        current_time = self._clock()

        if self._last_refresh is None:
            return self._refresh_locked()

        elapsed = current_time - self._last_refresh

        if elapsed >= self._refresh_interval_seconds:
            return self._refresh_locked()

        return len(self._index.list_applications())

    def _refresh_locked(self) -> int:
        count = self._index.refresh()
        self._last_refresh = self._clock()
        return count
