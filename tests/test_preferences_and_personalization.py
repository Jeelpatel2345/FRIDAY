from __future__ import annotations

from types import SimpleNamespace

from app.automation.command_router import NaturalLanguageCommandRouter
from app.automation.default_applications import create_default_application_registry
from app.automation.website_launcher import WebsiteLauncher
from app.core.assistant import FridayAssistant
from app.core.preferences import AssistantPreferences, PreferencesManager
from app.memory.database import Database
from app.memory.settings_store import SettingsStore


class FakeAIProvider:
    def __init__(self):
        self.last_prompt = None
        self.last_system_prompt = None

    def generate_response(self, prompt, system_prompt=None):
        self.last_prompt = prompt
        self.last_system_prompt = system_prompt
        return "Acknowledged."


def test_preferences_persist_across_database_restart(tmp_path):
    db_url = f"sqlite:///{(tmp_path / 'prefs.db').as_posix()}"

    db1 = Database(db_url)
    db1.initialize()
    store1 = SettingsStore(db1)
    mgr1 = PreferencesManager(store1)
    mgr1.save(
        AssistantPreferences(
            assistant_name="FRIDAY",
            persona="Executive Assistant",
            tone="Formal",
            language="en-US",
            voice_id="voice-zira",
            voice_rate=195,
            voice_volume=0.85,
            voice_continuous_listening=True,
        )
    )
    db1.close()

    db2 = Database(db_url)
    db2.initialize()
    store2 = SettingsStore(db2)
    mgr2 = PreferencesManager(store2)
    loaded = mgr2.load()
    db2.close()

    assert loaded.persona == "Executive Assistant"
    assert loaded.tone == "Formal"
    assert loaded.language == "en-US"
    assert loaded.voice_id == "voice-zira"
    assert loaded.voice_rate == 195
    assert loaded.voice_volume == 0.85
    assert loaded.voice_continuous_listening is True


def test_personalization_affects_assistant_system_prompt():
    provider = FakeAIProvider()
    assistant = FridayAssistant(ai_provider=provider)
    assistant.start()
    assistant.configure_personalization(
        name="FRIDAY",
        persona="Study Companion",
        tone="Formal",
        language="en-GB",
    )

    assistant.respond("Explain neural networks")

    assert provider.last_system_prompt is not None
    assert "Study Companion" in provider.last_system_prompt
    assert "Formal" in provider.last_system_prompt
    assert "en-GB" in provider.last_system_prompt


def test_apply_preferences_updates_voice_assistant():
    calls = {}

    class FakeVoiceAssistant:
        def __init__(self):
            self.speech_to_text = SimpleNamespace(
                audio_capture=SimpleNamespace(
                    set_device=lambda dev: calls.setdefault("device", dev)
                )
            )

        def configure_synthesis(self, **kwargs):
            calls["synthesis"] = kwargs

    assistant = FridayAssistant()
    voice_assistant = FakeVoiceAssistant()
    prefs = AssistantPreferences(
        assistant_name="FRIDAY",
        persona="Creative Partner",
        tone="Professional",
        language="en-US",
        voice_id="voice-zira",
        voice_rate=185,
        voice_volume=0.9,
        voice_input_device=2,
    )

    PreferencesManager.apply_to_services(
        prefs,
        assistant=assistant,
        voice_assistant=voice_assistant,
    )

    assert assistant.tone == "Professional"
    assert assistant.persona == "Creative Partner"
    assert calls["synthesis"] == {
        "rate": 185,
        "volume": 0.9,
        "voice_id": "voice-zira",
        "language": "en-US",
    }
    assert calls["device"] == 2


def test_command_router_routes_web_search_safely():
    router = NaturalLanguageCommandRouter(create_default_application_registry())

    google_req = router.route("Search for Python tutorials")
    yt_req = router.route("Search YouTube for Iron Man soundtrack")

    assert google_req is not None
    assert google_req.action == "website.open"
    assert google_req.parameters["url"] == "https://www.google.com/search?q=python+tutorials"

    assert yt_req is not None
    assert yt_req.action == "website.open"
    assert yt_req.parameters["url"] == "https://www.youtube.com/results?search_query=iron+man+soundtrack"


def test_search_url_executes_via_approved_website_launcher():
    opened = []

    class FakeBrowser:
        def open(self, url, new=0):
            opened.append(url)
            return True

    launcher = WebsiteLauncher(browser=FakeBrowser())
    result = launcher.open_website(
        {"url": "https://www.google.com/search?q=python+tutorials"}
    )

    assert result.success is True
    assert opened == ["https://www.google.com/search?q=python+tutorials"]
