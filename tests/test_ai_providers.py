
import pytest

from app.ai.providers import (
    AIProvider,
    OpenAIProvider,
    create_ai_provider,
)
import json

import app.ai.providers.ollama_provider as ollama_module
from app.ai.providers.ollama_provider import OllamaProvider

import io
from urllib.error import HTTPError

def test_openai_generate_response_success():
    client = FakeOpenAIClient("  Hello from FRIDAY!  ")
    provider = OpenAIProvider(
        api_key="test-key",
        model="gpt-test",
        client=client,
    )

    result = provider.generate_response("  Hello  ")

    assert result == "Hello from FRIDAY!"
    assert client.responses.last_call == {
        "model": "gpt-test",
        "instructions": "You are FRIDAY, a helpful virtual assistant.",
        "input": "Hello",
    }


def test_openai_uses_custom_system_prompt():
    client = FakeOpenAIClient("Custom response")
    provider = OpenAIProvider(
        api_key="test-key",
        model="gpt-test",
        client=client,
    )

    provider.generate_response(
        "Hello",
        system_prompt="  You are a coding assistant.  ",
    )

    assert client.responses.last_call["instructions"] == (
        "You are a coding assistant."
    )


@pytest.mark.parametrize(
    "system_prompt",
    [None, "", "   ", 123],
)
def test_openai_uses_default_system_prompt(system_prompt):
    client = FakeOpenAIClient("Response")
    provider = OpenAIProvider(
        api_key="test-key",
        model="gpt-test",
        client=client,
    )

    provider.generate_response(
        "Hello",
        system_prompt=system_prompt,
    )

    assert client.responses.last_call["instructions"] == (
        "You are FRIDAY, a helpful virtual assistant."
    )


@pytest.mark.parametrize(
    "prompt",
    ["", "   ", None, 123],
)
def test_openai_rejects_invalid_prompt(prompt):
    client = FakeOpenAIClient("Response")
    provider = OpenAIProvider(
        api_key="test-key",
        model="gpt-test",
        client=client,
    )

    with pytest.raises(ValueError, match="Prompt cannot be empty"):
        provider.generate_response(prompt)


@pytest.mark.parametrize(
    "output_text",
    ["", "   ", None, 123],
)
def test_openai_rejects_empty_or_invalid_response(output_text):
    client = FakeOpenAIClient(output_text)
    provider = OpenAIProvider(
        api_key="test-key",
        model="gpt-test",
        client=client,
    )

    with pytest.raises(
        RuntimeError,
        match="The AI provider returned an empty response",
    ):
        provider.generate_response("Hello")

def test_ai_provider_base_method_raises_not_implemented():
    with pytest.raises(NotImplementedError):
        AIProvider.generate_response(
            object(),
            prompt="Hello",
        )

def test_factory_creates_openai_provider():
    provider = create_ai_provider(
        provider_name="openai",
        api_key="test-api-key",
        model="gpt-4.1-mini",
    )

    assert isinstance(provider, OpenAIProvider)
    assert isinstance(provider, AIProvider)


def test_factory_normalizes_provider_name():
    provider = create_ai_provider(
        provider_name=" OpenAI ",
        api_key="test-api-key",
        model="gpt-4.1-mini",
    )

    assert isinstance(provider, OpenAIProvider)

class FakeOpenAIResponse:
    def __init__(self, output_text):
        self.output_text = output_text


class FakeOpenAIResponses:
    def __init__(self, output_text):
        self.output_text = output_text
        self.last_call = None

    def create(self, **kwargs):
        self.last_call = kwargs
        return FakeOpenAIResponse(self.output_text)


class FakeOpenAIClient:
    def __init__(self, output_text):
        self.responses = FakeOpenAIResponses(output_text)

class FakeOllamaResponse:
    def __init__(self, data):
        self.data = json.dumps(data).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.data

def test_ollama_extracts_error_message_from_http_response(monkeypatch):
    error_body = json.dumps({
        "error": "Requested model is not available"
    }).encode("utf-8")

    http_error = HTTPError(
        url="http://localhost:11434/api/chat",
        code=500,
        msg="Internal Server Error",
        hdrs=None,
        fp=io.BytesIO(error_body),
    )

    def raise_http_error(*args, **kwargs):
        raise http_error

    monkeypatch.setattr(
        ollama_module,
        "urlopen",
        raise_http_error,
    )

    provider = OllamaProvider()

    with pytest.raises(
        RuntimeError,
        match="Requested model is not available",
    ):
        provider.generate_response("Hello")
        
    

def test_ollama_provider_initialization():
    provider = OllamaProvider(
        model="  qwen2.5:3b  ",
        base_url="  http://localhost:11434/  ",
        timeout=60,
    )

    assert provider.model == "qwen2.5:3b"
    assert provider.base_url == "http://localhost:11434"
    assert provider.timeout == 60.0


@pytest.mark.parametrize("model", ["", " ", None, 123])
def test_ollama_provider_rejects_invalid_model(model):
    with pytest.raises(ValueError, match="Ollama model name is required"):
        OllamaProvider(model=model)


@pytest.mark.parametrize("base_url", ["", " ", None, 123])
def test_ollama_provider_rejects_invalid_base_url(base_url):
    with pytest.raises(ValueError, match="Ollama base URL is required"):
        OllamaProvider(base_url=base_url)


@pytest.mark.parametrize(
    "timeout",
    [0, -1, True, float("inf"), float("-inf"), float("nan"), "120"],
)
def test_ollama_provider_rejects_invalid_timeout(timeout):
    with pytest.raises(
        ValueError,
        match="Timeout must be a positive finite number",
    ):
        OllamaProvider(timeout=timeout)


@pytest.mark.parametrize("prompt", ["", " ", None, 123])
def test_ollama_provider_rejects_invalid_prompt(prompt):
    provider = OllamaProvider()

    with pytest.raises(ValueError, match="Prompt cannot be empty"):
        provider.generate_response(prompt)


def test_ollama_provider_generates_response_with_system_prompt(monkeypatch):
    provider = OllamaProvider(
        model="qwen2.5:3b",
        base_url="http://localhost:11434",
    )

    def fake_urlopen(request, timeout):
        assert request.full_url == (
            "http://localhost:11434/api/chat"
        )
        assert request.get_method() == "POST"
        assert timeout == 120.0

        payload = json.loads(request.data.decode("utf-8"))

        assert payload["model"] == "qwen2.5:3b"
        assert payload["stream"] is False
        assert payload["messages"] == [
            {"role": "system", "content": "You are FRIDAY."},
            {"role": "user", "content": "Hello FRIDAY"},
        ]

        return FakeOllamaResponse({
            "message": {
                "content": " Hello! How can I help you? "
            }
        })

    monkeypatch.setattr(
        ollama_module,
        "urlopen",
        fake_urlopen,
    )

    result = provider.generate_response(
        " Hello FRIDAY ",
        system_prompt=" You are FRIDAY. ",
    )

    assert result == "Hello! How can I help you?"


def test_ollama_provider_generates_response_without_system_prompt(
    monkeypatch,
):
    provider = OllamaProvider()

    def fake_urlopen(request, timeout):
        payload = json.loads(request.data.decode("utf-8"))

        assert payload["messages"] == [
            {"role": "user", "content": "Hello"}
        ]

        return FakeOllamaResponse({
            "message": {"content": "Hi there!"}
        })

    monkeypatch.setattr(
        ollama_module,
        "urlopen",
        fake_urlopen,
    )

    result = provider.generate_response(
        "Hello",
        system_prompt="   ",
    )

    assert result == "Hi there!"


def test_factory_rejects_unknown_provider():
    with pytest.raises(ValueError, match="Unsupported AI provider"):
        create_ai_provider(
            provider_name="unknown",
            api_key="test-api-key",
            model="test-model",
        )


def test_factory_rejects_empty_provider():
    with pytest.raises(ValueError, match="provider name is required"):
        create_ai_provider(
            provider_name=" ",
            api_key="test-api-key",
            model="test-model",
        )


def test_openai_provider_rejects_empty_api_key():
    with pytest.raises(ValueError, match="API key is required"):
        OpenAIProvider(
            api_key=" ",
            model="gpt-4.1-mini",
        )


def test_openai_provider_rejects_empty_model():
    with pytest.raises(ValueError, match="model name is required"):
        OpenAIProvider(
            api_key="test-api-key",
            model=" ",
        )


from urllib.error import HTTPError, URLError
import socket


def test_ollama_handles_http_404(monkeypatch):
    provider = OllamaProvider()

    def fake_urlopen(*args, **kwargs):
        raise HTTPError(
            url="http://localhost:11434/api/chat",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(ollama_module, "urlopen", fake_urlopen)

    with pytest.raises(RuntimeError, match="Ollama model or endpoint not found"):
        provider.generate_response("Hello")


def test_ollama_handles_http_error(monkeypatch):
    provider = OllamaProvider()

    def fake_urlopen(*args, **kwargs):
        raise HTTPError(
            url="http://localhost:11434/api/chat",
            code=500,
            msg="Server Error",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(ollama_module, "urlopen", fake_urlopen)

    with pytest.raises(RuntimeError, match="Ollama returned HTTP 500"):
        provider.generate_response("Hello")


def test_ollama_handles_timeout(monkeypatch):
    provider = OllamaProvider()

    def fake_urlopen(*args, **kwargs):
        raise TimeoutError()

    monkeypatch.setattr(ollama_module, "urlopen", fake_urlopen)

    with pytest.raises(RuntimeError, match="Ollama response timed out"):
        provider.generate_response("Hello")


def test_ollama_handles_socket_timeout(monkeypatch):
    provider = OllamaProvider()

    def fake_urlopen(*args, **kwargs):
        raise socket.timeout()

    monkeypatch.setattr(ollama_module, "urlopen", fake_urlopen)

    with pytest.raises(RuntimeError, match="Ollama response timed out"):
        provider.generate_response("Hello")


def test_ollama_handles_connection_error(monkeypatch):
    provider = OllamaProvider()

    def fake_urlopen(*args, **kwargs):
        raise URLError("Connection refused")

    monkeypatch.setattr(ollama_module, "urlopen", fake_urlopen)

    with pytest.raises(RuntimeError, match="Unable to connect to Ollama"):
        provider.generate_response("Hello")


def test_ollama_handles_os_error(monkeypatch):
    provider = OllamaProvider()

    def fake_urlopen(*args, **kwargs):
        raise OSError("Network failure")

    monkeypatch.setattr(ollama_module, "urlopen", fake_urlopen)

    with pytest.raises(RuntimeError, match="An error occurred"):
        provider.generate_response("Hello")


def test_ollama_handles_invalid_json(monkeypatch):
    provider = OllamaProvider()

    class InvalidJSONResponse(FakeOllamaResponse):
        def __init__(self):
            self.data = b"{invalid json"

    monkeypatch.setattr(
        ollama_module,
        "urlopen",
        lambda *args, **kwargs: InvalidJSONResponse(),
    )

    with pytest.raises(RuntimeError, match="invalid response"):
        provider.generate_response("Hello")


def test_ollama_handles_non_dictionary_response(monkeypatch):
    provider = OllamaProvider()

    monkeypatch.setattr(
        ollama_module,
        "urlopen",
        lambda *args, **kwargs: FakeOllamaResponse(["invalid"]),
    )

    with pytest.raises(RuntimeError, match="invalid response structure"):
        provider.generate_response("Hello")


def test_ollama_handles_api_error_response(monkeypatch):
    provider = OllamaProvider()

    monkeypatch.setattr(
        ollama_module,
        "urlopen",
        lambda *args, **kwargs: FakeOllamaResponse({
            "error": "Model unavailable"
        }),
    )

    with pytest.raises(RuntimeError, match="Ollama error: Model unavailable"):
        provider.generate_response("Hello")


def test_ollama_handles_missing_message(monkeypatch):
    provider = OllamaProvider()

    monkeypatch.setattr(
        ollama_module,
        "urlopen",
        lambda *args, **kwargs: FakeOllamaResponse({}),
    )

    with pytest.raises(RuntimeError, match="valid message"):
        provider.generate_response("Hello")


def test_ollama_handles_empty_content(monkeypatch):
    provider = OllamaProvider()

    monkeypatch.setattr(
        ollama_module,
        "urlopen",
        lambda *args, **kwargs: FakeOllamaResponse({
            "message": {"content": "   "}
        }),
    )

    with pytest.raises(RuntimeError, match="empty response"):
        provider.generate_response("Hello")

