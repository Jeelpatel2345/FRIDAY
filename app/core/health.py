
from collections.abc import Callable
from datetime import datetime, timezone

from app.utils.logger import logger


class HealthMonitor:

    def __init__(self):
        self._checks: dict[str, Callable[[], bool]] = {}

    def register_check(
        self,
        name: str,
        check: Callable[[], bool]
    ) -> None:
        if not name.strip():
            raise ValueError("Health check name cannot be empty.")

        self._checks[name] = check

    def run_checks(self) -> dict:
        results = {}

        for name, check in self._checks.items():
            try:
                results[name] = bool(check())
            except Exception:
                logger.exception("Health check failed: %s", name)
                results[name] = False

        overall_status = (
            "healthy"
            if all(results.values())
            else "unhealthy"
        )

        return {
            "status": overall_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "checks": results
        }
