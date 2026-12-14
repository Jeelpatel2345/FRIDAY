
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


def test_default_prompt_encourages_natural_greetings():
    prompt = build_system_prompt()

    assert "greet them warmly and naturally" in prompt
    assert "Do not simply repeat the user's greeting" in prompt


def test_default_prompt_encourages_conversational_personality():
    prompt = build_system_prompt()

    assert "Speak naturally" in prompt
    assert "friendly person having a genuine conversation" in prompt
    assert "light humour" in prompt


def test_default_prompt_supports_adaptive_response_length():
    prompt = build_system_prompt()

    assert "ADAPTIVE RESPONSE LENGTH" in prompt
    assert "Do not make every answer long" in prompt
    assert "Adapt naturally" in prompt


def test_default_prompt_supports_conversation_continuity():
    prompt = build_system_prompt()

    assert "ongoing conversation" in prompt
    assert "conversation history" in prompt
    assert "Never pretend to remember" in prompt


def test_default_prompt_supports_balanced_personality():
    prompt = build_system_prompt()

    assert "conversational companion" in prompt
    assert "professional assistant" in prompt
    assert "Be friendly without being intrusive" in prompt


def test_friendly_tone_includes_natural_humour():
    prompt = build_personalized_system_prompt(tone="Friendly")

    assert "Active tone (Friendly)" in prompt
    assert "light humour when appropriate" in prompt


def test_professional_tone_remains_approachable():
    prompt = build_personalized_system_prompt(tone="Professional")

    assert "Active tone (Professional)" in prompt
    assert "approachable" in prompt


def test_formal_tone_avoids_overly_casual_language():
    prompt = build_personalized_system_prompt(tone="Formal")

    assert "Active tone (Formal)" in prompt
    assert "Avoid slang" in prompt
 

def test_response_formatting_supports_casual_conversation():
    prompt = build_system_prompt()

    assert "CASUAL CONVERSATION" in prompt
    assert "natural, friendly paragraphs" in prompt
    assert "Avoid unnecessary headings" in prompt


def test_response_formatting_supports_simple_questions():
    prompt = build_system_prompt()

    assert "SIMPLE QUESTIONS" in prompt
    assert "Start with a direct answer" in prompt


def test_response_formatting_supports_technical_explanations():
    prompt = build_system_prompt()

    assert "TECHNICAL EXPLANATIONS" in prompt
    assert "practical examples and code snippets" in prompt


def test_response_formatting_supports_step_by_step_instructions():
    prompt = build_system_prompt()

    assert "STEP-BY-STEP INSTRUCTIONS" in prompt
    assert "Use numbered steps in the correct order" in prompt
    assert "verify the result" in prompt


def test_response_formatting_supports_comparisons():
    prompt = build_system_prompt()

    assert "COMPARISONS" in prompt
    assert "Markdown table" in prompt


def test_response_formatting_supports_programming_requests():
    prompt = build_system_prompt()

    assert "CODE AND PROGRAMMING" in prompt
    assert "complete file" in prompt
    assert "untested code" in prompt


def test_response_formatting_supports_long_answers():
    prompt = build_system_prompt()

    assert "LONG-FORM ANSWERS" in prompt
    assert "descriptive headings" in prompt


def test_response_formatting_supports_writing_requests():
    prompt = build_system_prompt()

    assert "WRITING AND DOCUMENT REQUESTS" in prompt
    assert "ready-to-use content" in prompt


def test_response_formatting_adapts_to_user_request():
    prompt = build_system_prompt()

    assert "ADAPTIVE FORMATTING RULE" in prompt
    assert "A greeting should feel like a conversation" in prompt
    assert "A procedure should feel like an actionable guide" in prompt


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
