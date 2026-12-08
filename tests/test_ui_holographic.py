from __future__ import annotations

import os
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from app.automation.command_router import NaturalLanguageCommandRouter
from app.automation.default_applications import create_default_application_registry
from app.automation.models import ActionRequest, ActionResult
from app.core.assistant import FridayAssistant
from app.core.events import EventBus
from app.core.health import HealthMonitor
from app.core.preferences import AssistantPreferences, PreferencesManager
from app.core.services import ServiceContainer
from app.memory.conversation_repository import ConversationRepository
from app.memory.database import Database
from app.memory.settings_store import SettingsStore
from app.memory.user_memory_repository import UserMemoryRepository
from app.ai.conversation_manager import ConversationManager
from app.ui.avatar_widget import AvatarState, HolographicAvatarWidget
from app.ui.main_window import FridayMainWindow
from app.voice.base import VoiceDescriptor


@pytest.fixture(scope="module")
def qt_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    yield app


class FakeAIProvider:
    def generate_response(self, prompt, system_prompt=None):
        return f"AI reply to: {prompt}"


class FakeCommandExecutor:
    def __init__(self):
        self.executed = []

    def execute(self, request: ActionRequest) -> ActionResult:
        self.executed.append(request)
        return ActionResult(success=True, message="Opened YouTube successfully.")


class FakeVoiceAssistant:
    def __init__(self):
        self.stopped = 0
        self.configured = []
        self.spoken = []
        self.speech_to_text = SimpleNamespace(
            audio_capture=SimpleNamespace(
                list_input_devices=lambda: [{"index": 1, "name": "Test Mic", "channels": 1}],
                set_device=lambda dev: None,
            )
        )

    def list_voices(self):
        return [
            VoiceDescriptor(voice_id="david", name="Microsoft David", gender="male", languages=("en-US",)),
            VoiceDescriptor(voice_id="zira", name="Microsoft Zira", gender="female", languages=("en-US",)),
        ]

    def configure_synthesis(self, **kwargs):
        self.configured.append(kwargs)

    def speak_text(self, text, word_callback=None, stop_event=None):
        self.spoken.append(text)
        if word_callback:
            word_callback("Hello")

    def stop(self):
        self.stopped += 1


def _build_test_window(tmp_path):
    db = Database(f"sqlite:///{(tmp_path / 'ui_test.db').as_posix()}")
    db.initialize()
    settings_store = SettingsStore(db)
    prefs_mgr = PreferencesManager(settings_store)
    conv_repo = ConversationRepository(db)
    conv_mgr = ConversationManager(conv_repo, settings_store=settings_store)
    conv_mgr.start_conversation()
    mem_repo = UserMemoryRepository(db)

    registry = create_default_application_registry()
    router = NaturalLanguageCommandRouter(registry)
    executor = FakeCommandExecutor()
    assistant = FridayAssistant(
        ai_provider=FakeAIProvider(),
        conversation_manager=conv_mgr,
        user_memory_repository=mem_repo,
        command_router=router,
        command_executor=executor,
    )
    assistant.start()

    voice = FakeVoiceAssistant()
    services = ServiceContainer()
    services.register("assistant", assistant)
    services.register("event_bus", EventBus())
    services.register("database", db)
    services.register("settings_store", settings_store)
    services.register("preferences_manager", prefs_mgr)
    services.register("conversation_manager", conv_mgr)
    services.register("user_memory_repository", mem_repo)
    services.register("application_registry", registry)
    services.register("command_router", router)
    services.register("command_executor", executor)
    services.register("voice_assistant", voice)

    health = HealthMonitor()
    health.register_check("assistant", lambda: assistant.is_running)
    health.register_check("database", db.health_check)
    services.register("health_monitor", health)

    win = FridayMainWindow(health, services)
    return win, db, assistant, executor, voice, prefs_mgr


def test_avatar_widget_state_transitions(qt_app):
    widget = HolographicAvatarWidget()
    try:
        assert widget.state == AvatarState.IDLE

        widget.set_state(AvatarState.LISTENING)
        widget.set_audio_level(0.6)
        assert widget.state == AvatarState.LISTENING

        widget.set_state(AvatarState.THINKING)
        assert widget.state == AvatarState.THINKING

        widget.set_state(AvatarState.SPEAKING)
        widget.pulse_speech_word("FRIDAY")
        assert widget.state == AvatarState.SPEAKING

        widget.set_state(AvatarState.ERROR, "Microphone unavailable")
        assert widget.state == AvatarState.ERROR
        assert widget.error_message == "Microphone unavailable"

        widget.set_state(AvatarState.IDLE)
        assert widget.state == AvatarState.IDLE
        assert widget.error_message == ""
    finally:
        widget.stop_animations()


def test_window_navigation_and_settings_persistence(qt_app, tmp_path):
    win, db, assistant, executor, voice, prefs_mgr = _build_test_window(tmp_path)
    try:
        assert win.pages.count() == 5
        for idx, name in enumerate(("Assistant", "Dashboard", "Knowledge", "Integrations", "Settings")):
            win.show_page(idx, name)
            assert win.pages.currentIndex() == idx

        # Save custom voice & tone settings via SettingsPage
        win.settings_page.tone_combo.setCurrentText("Formal")
        win.settings_page.rate_slider.setValue(200)
        win.settings_page.volume_slider.setValue(80)
        zira_idx = win.settings_page.voice_combo.findData("zira")
        assert zira_idx >= 0
        win.settings_page.voice_combo.setCurrentIndex(zira_idx)
        win.settings_page.save_button.click()

        saved = prefs_mgr.load()
        assert saved.tone == "Formal"
        assert saved.voice_rate == 200
        assert saved.voice_volume == 0.8
        assert saved.voice_id == "zira"
        assert assistant.tone == "Formal"
        assert voice.configured[-1]["voice_id"] == "zira"
    finally:
        win.close()
        db.close()


def test_typed_automation_and_error_handling_and_shutdown(qt_app, tmp_path):
    win, db, assistant, executor, voice, _prefs = _build_test_window(tmp_path)
    try:
        # Disable auto_speak so typed automation doesn't spawn audio playback in test
        win.preferences.voice_auto_speak = False

        win.send_message_text("Open YouTube")
        if win.active_worker is not None:
            win.active_worker.wait(3000)
        qt_app.processEvents()

        assert len(executor.executed) == 1
        assert executor.executed[0].action == "website.open"
        assert "Opening YouTube" in win.assistant_page.chat_display.toPlainText() or "Opened YouTube" in win.assistant_page.chat_display.toPlainText()

        # Simulate voice automation result delivery on UI
        win._on_speech_recognized("Open YouTube")
        win._on_voice_response_ready(
            SimpleNamespace(
                recognized_text="Open YouTube",
                response_text="Opening YouTube.",
                interaction_type="automation",
            )
        )
        assert "Opening YouTube." in win.assistant_page.chat_display.toPlainText()

        # Simulate error state transition
        win._on_worker_error("Microphone unavailable")
        assert win.assistant_page.avatar_widget.state == AvatarState.ERROR
        assert win.assistant_page.feedback_banner.isVisibleTo(win.assistant_page) or win.assistant_page.feedback_banner.text() == "Microphone unavailable"
    finally:
        win.close()
        assert voice.stopped >= 1
        db.close()


def test_voice_worker_transitions_and_duplicate_guard(qt_app, tmp_path):
    win, db, assistant, executor, voice, _prefs = _build_test_window(tmp_path)
    try:
        voice.listen_once = lambda **kwargs: "Open Calculator"
        voice.process_recognized_text = lambda text: SimpleNamespace(
            recognized_text=text,
            response_text="Opening Calculator.",
            interaction_type="automation",
        )

        observed_states = []
        orig_set_state = win.assistant_page.set_avatar_state

        def capture_state(state, message=""):
            observed_states.append(str(state.value if hasattr(state, "value") else state))
            return orig_set_state(state, message)

        win.assistant_page.set_avatar_state = capture_state

        win.toggle_voice_interaction()
        worker = win.active_worker
        assert worker is not None

        # Duplicate text submission while voice worker is active must be ignored.
        win.send_message_text("Should be ignored while busy")
        assert win.active_worker is worker

        worker.wait(3000)
        qt_app.processEvents()

        assert "listening" in observed_states
        assert "thinking" in observed_states
        assert "speaking" in observed_states
        assert observed_states[-1] == "idle"
        assert "Opening Calculator." in win.assistant_page.chat_display.toPlainText()
        assert voice.spoken == ["Opening Calculator."]
    finally:
        win.close()
        db.close()


def test_dashboard_telemetry_tables_and_service_filter(qt_app, tmp_path):
    win, db, _assistant, _executor, _voice, _prefs = _build_test_window(tmp_path)
    try:
        win.show_page(1, "Dashboard")
        qt_app.processEvents()

        assert win.dashboard_page.subsystem_table.rowCount() >= 6
        assert win.dashboard_page.services_table.rowCount() >= 10

        win.dashboard_page.service_filter.setText("assistant")
        filtered_rows = win.dashboard_page.services_table.rowCount()
        assert 1 <= filtered_rows <= 3
    finally:
        win.close()
        db.close()
