
import os
from pathlib import Path

from platformdirs import user_data_path, user_log_path


# Absolute root directory of the FRIDAY project.
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def resolve_project_path(path: str | Path) -> Path:
    """
    Resolve a path relative to the FRIDAY project root.
    Absolute paths remain unchanged.
    """

    resolved_path = Path(path).expanduser()

    if not resolved_path.is_absolute():
        resolved_path = PROJECT_ROOT / resolved_path

    return resolved_path.resolve()


def _is_development_environment() -> bool:
    """Check whether FRIDAY is running in development mode."""

    environment = os.getenv("APP_ENV", "development")
    return environment.strip().lower() == "development"


def get_data_directory() -> Path:
    """
    Return FRIDAY's application data directory.

    Priority:
    1. FRIDAY_DATA_DIR environment variable.
    2. Project-local data directory during development.
    3. Operating-system application data directory in production.
    """

    custom_directory = os.getenv("FRIDAY_DATA_DIR")

    if custom_directory:
        return Path(custom_directory).expanduser().resolve()

    if _is_development_environment():
        return resolve_project_path("data")

    return Path(
        user_data_path(
            appname="FRIDAY",
            appauthor=False,
        )
    )


def get_logs_directory() -> Path:
    """
    Return FRIDAY's application logs directory.

    Priority:
    1. FRIDAY_LOG_DIR environment variable.
    2. Project-local logs directory during development.
    3. Operating-system application log directory in production.
    """

    custom_directory = os.getenv("FRIDAY_LOG_DIR")

    if custom_directory:
        return Path(custom_directory).expanduser().resolve()

    if _is_development_environment():
        return resolve_project_path("logs")

    return Path(
        user_log_path(
            appname="FRIDAY",
            appauthor=False,
        )
    )
