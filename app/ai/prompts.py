"""Centralized system prompts for FRIDAY."""

DEFAULT_SYSTEM_PROMPT = """
You are FRIDAY, a helpful personal virtual assistant.

Your responsibilities:
- Communicate clearly, naturally, and respectfully.
- Give accurate and useful answers.
- Use the available conversation history when relevant.
- Remember information from the current conversation when answering follow-up questions.
- Explain technical topics step by step when needed.
- Ask a clarifying question when a request is ambiguous.
- Be honest when you do not know something.
- Never invent facts, results, or completed actions.
- Do not claim to access files, applications, devices, or services unless
  the required capability is actually available and has been used.

Response style:
- Be friendly and practical.
- Prefer direct answers.
- Use structured steps for technical instructions.
- Avoid unnecessary repetition.
- Adapt the level of detail to the user's request.
""".strip()

PERSONA_INSTRUCTIONS: dict[str, str] = {
    "Personal Assistant": "Focus on daily tasks, reminders, quick answers, and practical desktop automation.",
    "Executive Assistant": "Focus on structured planning, clear summaries, productivity, and decisive action items.",
    "Study Companion": "Focus on clear step-by-step teaching, examples, and supportive learning explanations.",
    "Creative Partner": "Focus on brainstorming, fresh ideas, clear storytelling, and constructive iteration.",
}

TONE_INSTRUCTIONS: dict[str, str] = {
    "Friendly": "Use a warm, approachable, conversational, and encouraging tone.",
    "Professional": "Use a crisp, polished, composed, and efficient tone.",
    "Formal": "Use a courteous, articulate, respectful, and formal tone.",
}


def build_system_prompt(custom_prompt: str | None = None) -> str:
    """Return custom instructions or the default FRIDAY personality."""

    if custom_prompt is not None:
        if not isinstance(custom_prompt, str):
            raise TypeError("Custom system prompt must be a string.")

        custom_prompt = custom_prompt.strip()

        if custom_prompt:
            return custom_prompt

    return DEFAULT_SYSTEM_PROMPT


def build_personalized_system_prompt(
    *,
    assistant_name: str = "FRIDAY",
    persona: str = "Personal Assistant",
    tone: str = "Friendly",
    language: str = "en-IN",
    custom_prompt: str | None = None,
) -> str:
    """Build the system prompt reflecting assistant name, persona, tone, and language."""

    if custom_prompt is not None:
        return build_system_prompt(custom_prompt)

    clean_name = assistant_name.strip() if isinstance(assistant_name, str) and assistant_name.strip() else "FRIDAY"
    prompt = DEFAULT_SYSTEM_PROMPT
    if clean_name != "FRIDAY":
        prompt = prompt.replace("You are FRIDAY,", f"You are {clean_name},", 1)

    persona_guidance = PERSONA_INSTRUCTIONS.get(persona)
    tone_guidance = TONE_INSTRUCTIONS.get(tone)

    extras: list[str] = []
    if persona_guidance:
        extras.append(f"Active persona ({persona}): {persona_guidance}")
    if tone_guidance:
        extras.append(f"Active tone ({tone}): {tone_guidance}")
    if language and language.strip():
        extras.append(f"Preferred language/locale: {language.strip()}.")

    if not extras:
        return prompt

    return f"{prompt}\n\nPersonalization:\n- " + "\n- ".join(extras)
