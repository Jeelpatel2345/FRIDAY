
import logging

from app.core.config import settings
from app.core.paths import get_logs_directory


def setup_logger() -> logging.Logger:
    """
    Configure FRIDAY's centralized logging system.
    Supports Windows, Linux and macOS.
    """

    log_directory = get_logs_directory()
    log_directory.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("FRIDAY")

    logger.setLevel(settings.LOG_LEVEL.upper())
    logger.propagate = False

    # Prevent duplicate handlers.
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | "
        "%(module)s | %(message)s"
    )

    # Main application log.
    file_handler = logging.FileHandler(
        log_directory / "friday.log",
        encoding="utf-8"
    )

    # Separate error log.
    error_handler = logging.FileHandler(
        log_directory / "friday_error.log",
        encoding="utf-8"
    )

    error_handler.setLevel(logging.ERROR)

    # Console output.
    console_handler = logging.StreamHandler()
    console_handler.setLevel(settings.LOG_LEVEL.upper())

    file_handler.setLevel(settings.LOG_LEVEL.upper())

    file_handler.setFormatter(formatter)
    error_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(error_handler)
    logger.addHandler(console_handler)

    return logger


logger = setup_logger()
