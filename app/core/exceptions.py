
class FridayError(Exception):
    """Base exception for FRIDAY."""


class ConfigurationError(FridayError):
    """Invalid application configuration."""


class DatabaseError(FridayError):
    """Database operation failed."""


class ServiceError(FridayError):
    """Application service failed."""


class SecurityError(FridayError):
    """Security-related operation failed."""
