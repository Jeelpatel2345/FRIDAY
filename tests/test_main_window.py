
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication

from app.ui.avatar_widget import AvatarState
from app.ui.main_window import FridayMainWindow
from app.ui import main_window as main_window_module
from test_ui_holographic import _build_test_window


@pytest.fixture(scope="module")
def qt_app():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    yield app



@pytest.fixture
def window(qt_app, tmp_path):
    win, db, assistant, executor, voice, prefs_mgr = (
        _build_test_window(tmp_path)
    )
    yield win

    # Guard tests may assign object() as a busy-worker sentinel.
    # Restore the real idle state before closing the window.
    win.active_worker = None

    if win.clock_timer.isActive():
        win.clock_timer.stop()

    win.close()
    db.close()


class FakeSignal:
    def __init__(self):
        self.callbacks = []

    def connect(self, callback):
        self.callbacks.append(callback)

    def emit(self, *args):
        for callback in self.callbacks:
            callback(*args)

class FakeWorker:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.started = False
        self.stopped = False
        self.interrupted = False
        self.deleted = False

        for name in (
            "response_ready", "speaking_started", "speech_word",
            "speaking_finished", "error_occurred", "finished",
            "state_changed", "audio_level", "speech_detected",
            "recognized", "empty_recognition", "finished_ok",
        ):
            setattr(self, name, FakeSignal())

    def start(self):
        self.started = True

    def request_stop(self):
        self.stopped = True

    def interrupt_speaking(self):
        self.interrupted = True

    def isRunning(self):
        return False

    def wait(self, timeout=0):
        return True

    def deleteLater(self):
        self.deleted = True


class FakeVoiceWorker(FakeWorker):
    pass


class FakeTextWorker(FakeWorker):
    pass


class FakeTestVoiceWorker(FakeWorker):
    pass


def test_preference_callbacks_persist_changes(window):
    window._on_quick_persona_changed("Professional")
    assert window.preferences.persona == "Professional"

    window._on_quick_tone_changed("Formal")
    assert window.preferences.tone == "Formal"

    window._on_quick_continuous_changed(True)
    assert window.preferences.voice_continuous_listening is True

    window._on_quick_auto_speak_changed(False)
    assert window.preferences.voice_auto_speak is False


def test_send_message_starts_text_worker_and_handles_signals(
    window, monkeypatch
):
    monkeypatch.setattr(
        main_window_module,
        "TextInteractionWorker",
        FakeTextWorker,
    )

    window.send_message_text("  Hello FRIDAY  ")

    worker = window.active_worker

    assert isinstance(worker, FakeTextWorker)
    assert worker.started is True
    assert worker.args[1] == "Hello FRIDAY"

    worker.speaking_started.emit()
    assert window.assistant_page.avatar_widget.state == AvatarState.SPEAKING

    worker.response_ready.emit("Hello! How can I help?")
    assert "Hello! How can I help?" in (
        window.assistant_page.chat_display.toPlainText()
    )

    worker.speaking_finished.emit()
    assert window.assistant_page.avatar_widget.state == AvatarState.IDLE

    worker.finished.emit()
    assert window.active_worker is None
    assert worker.deleted is True


def test_send_message_worker_error_signal(window, monkeypatch):
    monkeypatch.setattr(
        main_window_module,
        "TextInteractionWorker",
        FakeTextWorker,
    )

    window.send_message_text("Test error handling")

    worker = window.active_worker
    worker.error_occurred.emit("Text worker failed")

    assert window.assistant_page.avatar_widget.state == AvatarState.ERROR
    assert "Text worker failed" in window.statusBar().currentMessage()

    worker.finished.emit()
    assert window.active_worker is None


def test_toggle_voice_starts_worker_and_handles_signals(
    window, monkeypatch
):
    monkeypatch.setattr(
        main_window_module,
        "VoiceInteractionWorker",
        FakeVoiceWorker,
    )

    window.active_worker = None
    window.voice_assistant = Mock()

    window.toggle_voice_interaction()

    worker = window.active_worker

    assert isinstance(worker, FakeVoiceWorker)
    assert worker.started is True

    worker.state_changed.emit(AvatarState.LISTENING)
    worker.audio_level.emit(0.5)
    worker.speech_detected.emit()
    worker.recognized.emit("Open calculator")

    assert "Open calculator" in (
        window.assistant_page.chat_display.toPlainText()
    )

    worker.response_ready.emit(
        SimpleNamespace(
            response_text="Calculator command received",
            interaction_type="voice",
        )
    )

    assert "Calculator command received" in (
        window.assistant_page.chat_display.toPlainText()
    )

    worker.empty_recognition.emit()
    assert "No clear speech detected" in (
        window.statusBar().currentMessage()
    )

    worker.finished.emit()

    assert window.active_worker is None
    assert worker.deleted is True


def test_voice_worker_automation_response(window, monkeypatch):
    monkeypatch.setattr(
        main_window_module,
        "VoiceInteractionWorker",
        FakeVoiceWorker,
    )

    window.voice_assistant = Mock()
    window.active_worker = None
    window.toggle_voice_interaction()

    worker = window.active_worker

    worker.response_ready.emit(
        SimpleNamespace(
            response_text="Opening browser",
            interaction_type="automation",
        )
    )

    assert "Opening browser" in (
        window.assistant_page.chat_display.toPlainText()
    )

    worker.finished.emit()


def test_voice_worker_error_signal(window, monkeypatch):
    monkeypatch.setattr(
        main_window_module,
        "VoiceInteractionWorker",
        FakeVoiceWorker,
    )

    window.voice_assistant = Mock()
    window.active_worker = None
    window.toggle_voice_interaction()

    worker = window.active_worker
    worker.error_occurred.emit("Microphone unavailable")

    assert window.assistant_page.avatar_widget.state == AvatarState.ERROR

    worker.finished.emit()


def test_test_voice_worker_signals(window, monkeypatch):
    monkeypatch.setattr(
        main_window_module,
        "TestVoiceWorker",
        FakeTestVoiceWorker,
    )

    window.voice_assistant = Mock()
    window.active_worker = None

    window._test_voice(window.preferences)

    worker = window.active_worker

    assert isinstance(worker, FakeTestVoiceWorker)
    assert worker.started is True

    worker.finished_ok.emit()
    assert "Voice test finished" in (
        window.statusBar().currentMessage()
    )

    worker.error_occurred.emit("Voice test failed")
    assert window.assistant_page.avatar_widget.state == AvatarState.ERROR

    worker.finished.emit()
    assert window.active_worker is None
    assert worker.deleted is True


def test_close_event_stops_running_worker(window):
    class RunningWorker(FakeWorker):
        def isRunning(self):
            return True

    worker = RunningWorker()
    window.active_worker = worker

    event = Mock()
    window.closeEvent(event)

    assert worker.stopped is True
    assert worker.waited if hasattr(worker, "waited") else True
    event.accept.assert_called_once()

def test_save_preferences_updates_status(window):
    prefs = window.preferences
    prefs.assistant_name = "FRIDAY TEST"

    window._save_preferences(prefs)

    assert window.preferences.assistant_name == "FRIDAY TEST"
    assert "Settings saved" in window.statusBar().currentMessage()


def test_load_history_without_manager_returns(window):
    window.conversation_manager = None
    window._load_active_conversation_history()


def test_load_history_exception_clears_display(window, monkeypatch):
    monkeypatch.setattr(
        window.conversation_manager,
        "get_history",
        Mock(side_effect=RuntimeError("history unavailable")),
    )

    clear = Mock()
    window.assistant_page.clear_chat_display = clear

    window._load_active_conversation_history()

    clear.assert_called_once()


def test_switch_conversation_without_manager_returns(window):
    window.conversation_manager = None
    window._switch_to_conversation("conversation-1")


def test_switch_conversation_while_busy_returns(window):
    window.active_worker = object()
    switch = Mock()
    window.conversation_manager.switch_conversation = switch

    window._switch_to_conversation("conversation-1")

    switch.assert_not_called()


def test_switch_conversation_success(window, monkeypatch):
    switch = Mock()
    monkeypatch.setattr(
        window.conversation_manager,
        "switch_conversation",
        switch,
    )

    window._switch_to_conversation("conversation-1")

    switch.assert_called_once_with("conversation-1")
    assert window.pages.currentIndex() == 0


def test_new_conversation_guards(window):
    window.conversation_manager = None
    window.start_new_conversation()

    window.conversation_manager = Mock()
    window.active_worker = object()
    window.start_new_conversation()
    window.conversation_manager.start_conversation.assert_not_called()


def test_new_conversation_success(window, monkeypatch):
    start = Mock()
    monkeypatch.setattr(
        window.conversation_manager,
        "start_conversation",
        start,
    )
    refresh = Mock()
    monkeypatch.setattr(window.knowledge_page, "refresh", refresh)

    window.start_new_conversation()

    start.assert_called_once()
    refresh.assert_called_once()


def test_clear_conversation_guards(window):
    window.conversation_manager = None
    window.clear_active_conversation()

    window.conversation_manager = Mock()
    window.active_worker = object()
    window.clear_active_conversation()

    window.conversation_manager.clear_active_conversation.assert_not_called()


def test_clear_conversation_success(window, monkeypatch):
    clear = Mock()
    start = Mock()
    monkeypatch.setattr(
        window.conversation_manager,
        "clear_active_conversation",
        clear,
    )
    monkeypatch.setattr(
        window.conversation_manager,
        "start_conversation",
        start,
    )
    refresh = Mock()
    monkeypatch.setattr(window.knowledge_page, "refresh", refresh)

    window.clear_active_conversation()

    clear.assert_called_once()
    start.assert_called_once()
    refresh.assert_called_once()


def test_send_message_ignores_empty_or_busy(window):
    window.send_message_text("   ")
    assert window.active_worker is None

    window.active_worker = object()
    window.send_message_text("Hello")
    assert window.active_worker is not None


def test_send_message_without_assistant_shows_error(window):
    window.assistant = None

    window.send_message_text("Hello")

    assert window.assistant_page.avatar_widget.state == AvatarState.ERROR


def test_toggle_voice_guards(window):
    window.voice_assistant = None
    window.toggle_voice_interaction()
    assert window.assistant_page.avatar_widget.state == AvatarState.ERROR

    window.active_worker = object()
    window.voice_assistant = Mock()
    window.toggle_voice_interaction()
    assert window.active_worker is not None


def test_toggle_voice_stops_existing_voice_worker(window, monkeypatch):
    monkeypatch.setattr(
        main_window_module,
        "VoiceInteractionWorker",
        FakeVoiceWorker,
    )
    worker = FakeVoiceWorker()
    window.active_worker = worker

    window.toggle_voice_interaction()

    assert worker.stopped is True


def test_interrupt_voice_worker(window, monkeypatch):
    monkeypatch.setattr(
        main_window_module,
        "VoiceInteractionWorker",
        FakeVoiceWorker,
    )
    worker = FakeVoiceWorker()
    window.active_worker = worker

    window.interrupt_speech()

    assert worker.interrupted is True


@pytest.mark.parametrize(
    "worker_class",
    [FakeTextWorker, FakeTestVoiceWorker],
)
def test_interrupt_text_or_test_worker(window, monkeypatch, worker_class):
    monkeypatch.setattr(
        main_window_module,
        "TextInteractionWorker",
        FakeTextWorker,
    )
    monkeypatch.setattr(
        main_window_module,
        "TestVoiceWorker",
        FakeTestVoiceWorker,
    )
    worker = worker_class()
    window.active_worker = worker

    window.interrupt_speech()

    assert worker.stopped is True


def test_interrupt_falls_back_to_voice_assistant(window):
    window.active_worker = None
    window.voice_assistant = Mock()

    window.interrupt_speech()

    window.voice_assistant.stop.assert_called_once()


def test_interrupt_swallows_voice_stop_error(window):
    voice = Mock()
    voice.stop.side_effect = RuntimeError("stop failed")
    window.active_worker = None
    window.voice_assistant = voice

    window.interrupt_speech()


def test_voice_response_ignores_empty_result(window):
    before = window.assistant_page.chat_display.toPlainText()

    window._on_voice_response_ready(
        SimpleNamespace(response_text="", interaction_type="voice")
    )

    assert window.assistant_page.chat_display.toPlainText() == before


def test_voice_response_handles_normal_response(window):
    window._on_voice_response_ready(
        SimpleNamespace(
            response_text="Hello from voice",
            interaction_type="voice",
        )
    )

    assert "Hello from voice" in window.assistant_page.chat_display.toPlainText()


def test_voice_response_handles_automation(window):
    window._on_voice_response_ready(
        SimpleNamespace(
            response_text="Opening Calculator",
            interaction_type="automation",
        )
    )

    assert "Opening Calculator" in window.assistant_page.chat_display.toPlainText()


def test_test_voice_guards(window):
    window.voice_assistant = None
    window._test_voice(window.preferences)

    window.voice_assistant = Mock()
    window.active_worker = object()
    window._test_voice(window.preferences)


def test_test_voice_starts_worker(window, monkeypatch):
    monkeypatch.setattr(
        main_window_module,
        "TestVoiceWorker",
        FakeTestVoiceWorker,
    )
    window.active_worker = None

    window._test_voice(window.preferences)

    assert isinstance(window.active_worker, FakeTestVoiceWorker)
    assert window.active_worker.started is True


def test_speaking_finished_preserves_error_state(window):
    window.assistant_page.set_avatar_state(AvatarState.ERROR)

    window._on_speaking_finished()

    assert window.assistant_page.avatar_widget.state == AvatarState.ERROR


def test_speaking_finished_returns_to_idle(window):
    window.assistant_page.set_avatar_state(AvatarState.SPEAKING)

    window._on_speaking_finished()

    assert window.assistant_page.avatar_widget.state == AvatarState.IDLE


def test_cleanup_worker_deletes_worker(window):
    worker = FakeWorker()
    window.active_worker = worker

    window._cleanup_worker()

    assert window.active_worker is None
    assert worker.deleted is True


def test_cleanup_worker_preserves_error_state(window):
    worker = FakeWorker()
    window.active_worker = worker
    window.assistant_page.set_avatar_state(AvatarState.ERROR)

    window._cleanup_worker()

    assert window.assistant_page.avatar_widget.state == AvatarState.ERROR
    assert worker.deleted is True


def test_refresh_health_degraded_status(window, monkeypatch):
    monkeypatch.setattr(
        window.health_monitor,
        "run_checks",
        lambda: {"status": "degraded"},
    )

    window.refresh_health()

    assert "DEGRADED" in window.assistant_page.online_badge.text()


def test_refresh_health_exception_is_handled(window, monkeypatch):
    monkeypatch.setattr(
        window.health_monitor,
        "run_checks",
        Mock(side_effect=RuntimeError("health unavailable")),
    )

    window.refresh_health()

    assert "Health refresh failed" in window.statusBar().currentMessage()


def test_update_clock_sets_text(window):
    window._update_clock()

    assert window.assistant_page.clock_label.text()


def test_rescan_catalog_refreshes_integrations(window, monkeypatch):
    refresh_catalog = Mock()
    refresh_health = Mock()

    monkeypatch.setattr(
        window.integrations_page,
        "refresh_catalog",
        refresh_catalog,
    )
    monkeypatch.setattr(window, "refresh_health", refresh_health)

    window._rescan_catalog_from_dashboard()

    refresh_catalog.assert_called_once()
    refresh_health.assert_called_once()


def test_close_event_stops_timer_and_accepts_event(window):
    event = Mock()

    window.closeEvent(event)

    assert not window.clock_timer.isActive()
    event.accept.assert_called_once()


def test_close_event_swallows_voice_stop_error(window):
    voice = Mock()
    voice.stop.side_effect = RuntimeError("shutdown failure")
    window.voice_assistant = voice
    event = Mock()

    window.closeEvent(event)

    event.accept.assert_called_once()
