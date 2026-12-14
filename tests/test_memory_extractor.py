
import json

import pytest

from app.memory.memory_extractor import MemoryExtractor


class FakeAIProvider:
    def __init__(self, response):
        self.response = response
        self.last_prompt = None
        self.last_system_prompt = None

    def generate_response(self, prompt, system_prompt=None):
        self.last_prompt = prompt
        self.last_system_prompt = system_prompt
        return self.response


class FakeMemoryRepository:
    def __init__(self):
        self.saved = []

    def get_all(self):
        return list(self.saved)

    def save(self, memory_key, content, category="general", *, source="user"):
        memory = {
            "memory_key": memory_key,
            "content": content,
            "category": category,
            "source": source,
        }

        # Simulate repository updates using the same memory key.
        for index, existing in enumerate(self.saved):
            if existing["memory_key"] == memory_key:
                if existing["source"] == "user" and source == "automatic":
                    return existing

                self.saved[index] = memory
                return memory

        self.saved.append(memory)
        return memory

def create_extractor(response):
    provider = FakeAIProvider(response)
    repository = FakeMemoryRepository()

    extractor = MemoryExtractor(provider, repository)

    return extractor, provider, repository

@pytest.mark.parametrize(
    "content",
    [
        "User password is example123.",
        "User shared their OTP 123456.",
        "User API key is abc123xyz.",
        "User has a bank account number 123456789.",
        "User has a medical condition requiring treatment.",
        "User shared their Aadhaar number 123456789012.",
        "User PAN is ABCDE1234F.",
        "User card number is 1234567890123456.",
    ],
)
def test_extract_rejects_sensitive_information(content):
    response = json.dumps({
        "memories": [
            {
                "memory_key": "sensitive_information",
                "content": content,
                "category": "general",
            }
        ]
    })

    extractor, _, repository = create_extractor(response)

    result = extractor.extract("Some conversation.")

    assert result == []
    assert repository.saved == []


def test_extract_allows_non_sensitive_project_information():
    response = json.dumps({
        "memories": [
            {
                "memory_key": "current_project",
                "content": "User is developing a Python virtual assistant.",
                "category": "projects",
            }
        ]
    })

    extractor, _, repository = create_extractor(response)

    result = extractor.extract(
        "I am developing a Python virtual assistant."
    )

    assert len(result) == 1
    assert repository.saved[0]["memory_key"] == "current_project"


def test_extract_allows_general_preferences():
    response = json.dumps({
        "memories": [
            {
                "memory_key": "response_preference",
                "content": "User prefers concise explanations.",
                "category": "preferences",
            }
        ]
    })

    extractor, _, repository = create_extractor(response)

    result = extractor.extract("I prefer concise explanations.")

    assert len(result) == 1
    assert repository.saved[0]["content"] == (
        "User prefers concise explanations."
    )

def test_extract_saves_valid_automatic_memory():
    response = json.dumps({
        "memories": [
            {
                "memory_key": "preferred_language",
                "content": "User prefers Python examples.",
                "category": "preferences",
            }
        ]
    })

    extractor, _, repository = create_extractor(response)

    result = extractor.extract("I prefer Python examples.")

    assert len(result) == 1
    assert repository.saved[0]["memory_key"] == "preferred_language"
    assert repository.saved[0]["source"] == "automatic"


def test_extract_returns_empty_for_empty_conversation():
    extractor, provider, repository = create_extractor("{}")

    result = extractor.extract("   ")

    assert result == []
    assert provider.last_prompt is None
    assert repository.saved == []


def test_extract_returns_empty_for_invalid_json():
    extractor, _, repository = create_extractor("not valid JSON")

    result = extractor.extract("I prefer Python.")

    assert result == []
    assert repository.saved == []


def test_extract_returns_empty_when_memories_is_not_a_list():
    extractor, _, repository = create_extractor(
        '{"memories": "invalid"}'
    )

    result = extractor.extract("I prefer Python.")

    assert result == []
    assert repository.saved == []


def test_extract_ignores_invalid_candidates():
    response = json.dumps({
        "memories": [
            {
                "memory_key": "",
                "content": "Some information",
                "category": "general",
            },
            {
                "memory_key": "valid_memory",
                "content": "User prefers concise answers.",
                "category": "preferences",
            },
        ]
    })

    extractor, _, repository = create_extractor(response)

    result = extractor.extract("I prefer concise answers.")

    assert len(result) == 1
    assert repository.saved[0]["memory_key"] == "valid_memory"


def test_extract_limits_candidates_to_five():
    response = json.dumps({
        "memories": [
            {
                "memory_key": f"memory_{index}",
                "content": f"Useful fact {index}",
                "category": "general",
            }
            for index in range(8)
        ]
    })

    extractor, _, repository = create_extractor(response)

    result = extractor.extract("Some conversation.")

    assert len(result) == 5
    assert len(repository.saved) == 5


def test_extract_supports_markdown_json_code_block():
    response = """```json
{
    "memories": [
        {
            "memory_key": "current_project",
            "content": "User is developing FRIDAY.",
            "category": "projects"
        }
    ]
}
```"""

    extractor, _, repository = create_extractor(response)

    result = extractor.extract("I am developing FRIDAY.")

    assert len(result) == 1
    assert repository.saved[0]["source"] == "automatic"


def test_extract_rejects_non_string_conversation():
    extractor, _, repository = create_extractor("{}")

    with pytest.raises(ValueError):
        extractor.extract(None)

    assert repository.saved == []


def test_extract_rejects_oversized_candidate():
    response = json.dumps({
        "memories": [
            {
                "memory_key": "valid_key",
                "content": "A" * 501,
                "category": "general",
            }
        ]
    })

    extractor, _, repository = create_extractor(response)

    result = extractor.extract("Some conversation.")

    assert result == []
    assert repository.saved == []
