
import pytest

from app.ai.prompts import (
    DEFAULT_SYSTEM_PROMPT,
    PERSONA_INSTRUCTIONS,
    TONE_INSTRUCTIONS,
    build_system_prompt,
    build_personalized_system_prompt,
)

def test_personalized_prompt_uses_default_settings():
    prompt = build_personalized_system_prompt()

    assert "You are FRIDAY," in prompt
    assert "Personal Assistant" in prompt
    assert "Friendly" in prompt
    assert "en-IN" in prompt


def test_personalized_prompt_uses_custom_assistant_name():
    prompt = build_personalized_system_prompt(
        assistant_name="Aarohi"
    )

    assert "You are Aarohi," in prompt
    assert "You are FRIDAY," not in prompt


def test_personalized_prompt_falls_back_for_blank_name():
    prompt = build_personalized_system_prompt(
        assistant_name="   "
    )

    assert "You are FRIDAY," in prompt


def test_personalized_prompt_falls_back_for_non_string_name():
    prompt = build_personalized_system_prompt(
        assistant_name=None
    )

    assert "You are FRIDAY," in prompt


@pytest.mark.parametrize(
    "persona,guidance",
    PERSONA_INSTRUCTIONS.items(),
)
def test_personalized_prompt_includes_persona_guidance(
    persona,
    guidance,
):
    prompt = build_personalized_system_prompt(persona=persona)

    assert f"Active persona ({persona}): {guidance}" in prompt


@pytest.mark.parametrize(
    "tone,guidance",
    TONE_INSTRUCTIONS.items(),
)
def test_personalized_prompt_includes_tone_guidance(
    tone,
    guidance,
):
    prompt = build_personalized_system_prompt(tone=tone)

    assert f"Active tone ({tone}): {guidance}" in prompt


def test_personalized_prompt_strips_language():
    prompt = build_personalized_system_prompt(
        language="  gu-IN  "
    )

    assert "Preferred language/locale: gu-IN." in prompt


@pytest.mark.parametrize("language", ["", "   ", None])
def test_personalized_prompt_ignores_empty_language(language):
    prompt = build_personalized_system_prompt(
        persona="Unknown",
        tone="Unknown",
        language=language,
    )

    assert "Personalization:" not in prompt


def test_personalized_prompt_with_unknown_persona_and_tone():
    prompt = build_personalized_system_prompt(
        persona="Unknown Persona",
        tone="Unknown Tone",
        language="en-IN",
    )

    assert "Unknown Persona" not in prompt
    assert "Unknown Tone" not in prompt
    assert "Preferred language/locale: en-IN." in prompt


def test_personalized_prompt_returns_base_when_no_extras():
    prompt = build_personalized_system_prompt(
        persona="Unknown",
        tone="Unknown",
        language="",
    )

    assert prompt == DEFAULT_SYSTEM_PROMPT


def test_personalized_prompt_custom_prompt_overrides_personalization():
    prompt = build_personalized_system_prompt(
        assistant_name="Aarohi",
        persona="Study Companion",
        tone="Professional",
        language="gu-IN",
        custom_prompt="  Always answer in Gujarati.  ",
    )

    assert prompt == "Always answer in Gujarati."
    assert "Aarohi" not in prompt
    assert "Personalization:" not in prompt


def test_personalized_prompt_empty_custom_prompt_uses_default():
    prompt = build_personalized_system_prompt(
        custom_prompt="   "
    )

    assert prompt == DEFAULT_SYSTEM_PROMPT



def test_default_prompt_is_not_empty():
    prompt = build_system_prompt()
    assert isinstance(prompt, str)
    assert prompt.strip()


def test_default_prompt_identifies_friday():
    prompt = build_system_prompt()
    assert "FRIDAY" in prompt


def test_default_prompt_contains_accuracy_instructions():
    prompt = build_system_prompt()
    assert "Never invent facts" in prompt


def test_custom_prompt_is_returned_unchanged():
    custom = "Always explain Python examples step by step."

    prompt = build_system_prompt(custom)

    assert prompt == custom
    assert DEFAULT_SYSTEM_PROMPT not in prompt


def test_empty_custom_prompt_uses_default():
    assert build_system_prompt("   ") == DEFAULT_SYSTEM_PROMPT


def test_non_string_custom_prompt_is_rejected():
    with pytest.raises(TypeError):
        build_system_prompt(123)
