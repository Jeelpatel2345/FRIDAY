
from app.memory.conversation_repository import ConversationRepository


def test_title_uses_first_sentence():
    title = ConversationRepository._build_title_from_message(
        "I want to learn Python. Explain it to me."
    )

    assert title == "I want to learn Python"


def test_title_normalizes_whitespace():
    title = ConversationRepository._build_title_from_message(
        "  hello    FRIDAY   how are you  "
    )

    assert title == "Hello FRIDAY how are you"


def test_title_is_limited_to_60_characters():
    message = "This is a very long message " * 10

    title = ConversationRepository._build_title_from_message(message)

    assert len(title) <= 60
    assert title.endswith("...")


def test_title_handles_single_word():
    title = ConversationRepository._build_title_from_message("python")

    assert title == "Python"


def test_title_handles_punctuation():
    title = ConversationRepository._build_title_from_message(
        "   Hello FRIDAY!!!  "
    )

    assert title == "Hello FRIDAY"


def test_title_handles_newlines():
    title = ConversationRepository._build_title_from_message(
        "Hello\nFRIDAY\nHow are you?"
    )

    assert title == "Hello FRIDAY How are you?"


def test_empty_content_returns_default_title():
    title = ConversationRepository._build_title_from_message("   ")

    assert title == "New Conversation"
