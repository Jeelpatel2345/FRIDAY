
import json
import math
import socket
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from app.ai.providers.base import AIProvider


class OllamaProvider(AIProvider):
    """Local AI provider powered by Ollama."""

    def __init__(
        self,
        model: str = "qwen2.5:3b",
        base_url: str = "http://localhost:11434",
        timeout: float = 120.0,
    ) -> None:

        if not isinstance(model, str) or not model.strip():
            raise ValueError("Ollama model name is required.")

        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("Ollama base URL is required.")

        parsed_url = urlsplit(base_url.strip())
        if (
            parsed_url.scheme not in {"http", "https"}
            or not parsed_url.netloc
            or parsed_url.username
            or parsed_url.password
        ):
            raise ValueError(
                "Ollama base URL must be a valid HTTP or HTTPS URL."
            )

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("Timeout must be a positive finite number.")

        self.model = model.strip()
        self.base_url = base_url.strip().rstrip("/")
        self.timeout = float(timeout)

    def generate_response(
        self,
        prompt: str,
        system_prompt: str | None = None,
    ) -> str:
        """Generate a response using the local Ollama model."""

        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        messages = []

        if isinstance(system_prompt, str) and system_prompt.strip():
            messages.append({
                "role": "system",
                "content": system_prompt.strip(),
            })

        messages.append({
            "role": "user",
            "content": prompt.strip(),
        })

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }

        try:
            request = Request(
                url=f"{self.base_url}/api/chat",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                method="POST",
            )

            with urlopen(request, timeout=self.timeout) as response:
                raw_response = response.read().decode("utf-8")

            result = json.loads(raw_response)

        except HTTPError as error:
            try:
                details = error.read().decode(
                    "utf-8",
                    errors="replace",
                )
            finally:
                error.close()

            try:
                error_data = json.loads(details)
                details = error_data.get("error", details)
            except (json.JSONDecodeError, AttributeError):
                pass

            if error.code == 404:
                raise RuntimeError(
                    f"Ollama model or endpoint not found: {details}. "
                    f"Check that model '{self.model}' is installed."
                ) from error

            raise RuntimeError(
                f"Ollama returned HTTP {error.code}: {details}"
            ) from error

        except (TimeoutError, socket.timeout) as error:
            raise RuntimeError(
                "Ollama response timed out. Try again."
            ) from error

        except URLError as error:
            raise RuntimeError(
                "Unable to connect to Ollama. "
                "Make sure Ollama is running on your computer."
            ) from error

        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise RuntimeError(
                "Ollama returned an invalid response."
            ) from error

        except OSError as error:
            raise RuntimeError(
                "An error occurred while communicating with Ollama."
            ) from error

        if not isinstance(result, dict):
            raise RuntimeError(
                "Ollama returned an invalid response structure."
            )

        if result.get("error"):
            raise RuntimeError(
                f"Ollama error: {result['error']}"
            )

        message = result.get("message")

        if not isinstance(message, dict):
            raise RuntimeError(
                "Ollama response does not contain a valid message."
            )

        content = message.get("content")

        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(
                "Ollama returned an empty response."
            )

        return content.strip()
