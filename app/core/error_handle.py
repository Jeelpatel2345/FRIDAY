
from app.utils.logger import logger


def handle_exception(
    error: Exception,
    context: str = "Application"
) -> str:
    """
    Log technical details and return a safe user-facing message.
    """

    logger.error(
        "%s failed: %s",
        context,
        type(error).__name__,
        exc_info=(type(error), error, error.__traceback__)
    )

    return (
        f"{context} encountered an error. "
        "Check the FRIDAY application logs for details."
    )
