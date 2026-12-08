
from openai import OpenAI

from app.ai.providers.base import AIProvider


class OpenAIProvider(AIProvider):
    """OpenAI implementation of the FRIDAY AI provider."""

    def __init__(
        self,
        api_key: str,
        model: str,
        client: OpenAI | None = None,
    ) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("OpenAI API key is required.")

        if not model or not model.strip():
            raise ValueError("OpenAI model name is required.")

        self.model = model.strip()

        self.client = client or OpenAI(
            api_key=api_key.strip(),
            timeout=30.0,
            max_retries=2,
        )

    def generate_response(
        self,
        prompt: str,
        system_prompt: str | None = None,
    ) -> str:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        instructions = (
            system_prompt.strip()
            if isinstance(system_prompt, str) and system_prompt.strip()
            else "You are FRIDAY, a helpful virtual assistant."
        )

        response = self.client.responses.create(
            model=self.model,
            instructions=instructions,
            input=prompt.strip(),
        )

        result = response.output_text

        if not isinstance(result, str) or not result.strip():
            raise RuntimeError("The AI provider returned an empty response.")

        return result.strip()
