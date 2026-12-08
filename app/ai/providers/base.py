
from abc import ABC, abstractmethod


class AIProvider(ABC):
    """Common interface for all FRIDAY AI providers."""

    @abstractmethod
    def generate_response(
        self,
        prompt: str,
        system_prompt: str | None = None,
    ) -> str:
        """Generate a text response from the AI provider."""
        raise NotImplementedError
