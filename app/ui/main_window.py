from __future__ import annotations

from datetime import datetime
from typing import Any

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.preferences import AssistantPreferences, PreferencesManager
from app.ui.avatar_widget import AvatarState
from app.ui.pages import (
    AssistantPage,
    DashboardPage,
    IntegrationsPage,
    KnowledgePage,
    SettingsPage,
)
from app.ui.theme import APP_STYLESHEET
from app.ui.workers import (
    TestVoiceWorker,
    TextInteractionWorker,
    VoiceInteractionWorker,
)


class FridayMainWindow(QMainWindow):
    """FRIDAY's redesigned holographic desktop assistant interface."""

    def __init__(self, health_monitor: Any, services: Any) -> None:
        super().__init__()

        self.health_monitor = health_monitor
        self.services = services
        self.assistant = services.get("assistant")
        self.voice_assistant = (
            services.get("voice_assistant")
            if services.has("voice_assistant")
            else None
        )
        self.conversation_manager = (
            services.get("conversation_manager")
            if services.has("conversation_manager")
            else getattr(self.assistant, "conversation_manager", None)
        )
        self.memory_repository = (
            services.get("user_memory_repository")
            if services.has("user_memory_repository")
            else getattr(self.assistant, "user_memory_repository", None)
        )
        self.preferences_manager = (
            services.get("preferences_manager")
            if services.has("preferences_manager")
            else PreferencesManager(
                settings_store=(
                    services.get("settings_store")
                    if services.has("settings_store")
                    else None
                )
            )
        )

        self.preferences = self.preferences_manager.load()
        self.active_worker: TextInteractionWorker | VoiceInteractionWorker | TestVoiceWorker | None = None

        self.setWindowTitle("FRIDAY | Holographic Personal AI Assistant")
        self.setMinimumSize(1120, 720)
        self.resize(1460, 920)
        self.setStyleSheet(APP_STYLESHEET)

        self._build_ui()
        self._connect_signals()
        self._populate_initial_state()
        self.refresh_health()

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(1000)
        self._update_clock()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._build_sidebar(root)

        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)

        self.assistant_page = AssistantPage()
        self.dashboard_page = DashboardPage()
        self.knowledge_page = KnowledgePage()
        self.integrations_page = IntegrationsPage()
        self.settings_page = SettingsPage()

        self.pages.addWidget(self.assistant_page)
        self.pages.addWidget(self.dashboard_page)
        self.pages.addWidget(self.knowledge_page)
        self.pages.addWidget(self.integrations_page)
        self.pages.addWidget(self.settings_page)

        self.show_page(0, "Assistant")

    def _build_sidebar(self, root: QHBoxLayout) -> None:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(215)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 24, 16, 18)
        layout.setSpacing(10)

        self.brand_label = QLabel("✦ FRIDAY")
        self.brand_label.setObjectName("brandTitle")
        subtitle = QLabel("HOLOGRAPHIC AI")
        subtitle.setObjectName("brandSubtitle")

        layout.addWidget(self.brand_label)
        layout.addWidget(subtitle)
        layout.addSpacing(22)

        self.nav_buttons: dict[str, QPushButton] = {}
        navigation = (
            ("Assistant", 0, "✧"),
            ("Dashboard", 1, "▦"),
            ("Knowledge", 2, "◈"),
            ("Integrations", 3, "⌘"),
            ("Settings", 4, "⚙"),
        )
        for name, index, icon in navigation:
            button = QPushButton(f"{icon}   {name}")
            button.clicked.connect(
                lambda _=False, i=index, n=name: self.show_page(i, n)
            )
            layout.addWidget(button)
            self.nav_buttons[name] = button

        layout.addStretch()

        status_panel = QFrame()
        status_panel.setObjectName("subCard")
        status_layout = QVBoxLayout(status_panel)
        status_layout.setContentsMargins(12, 12, 12, 12)
        status_layout.setSpacing(6)

        st_title = QLabel("CORE TELEMETRY")
        st_title.setObjectName("sectionTitle")
        self.sidebar_ai_status = QLabel("AI: Checking...")
        self.sidebar_voice_status = QLabel("Voice: Checking...")
        self.sidebar_memory_status = QLabel("Memory: Checking...")
        for lbl in (
            self.sidebar_ai_status,
            self.sidebar_voice_status,
            self.sidebar_memory_status,
        ):
            lbl.setObjectName("pageSubtitle")

        status_layout.addWidget(st_title)
        status_layout.addWidget(self.sidebar_ai_status)
        status_layout.addWidget(self.sidebar_voice_status)
        status_layout.addWidget(self.sidebar_memory_status)
        layout.addWidget(status_panel)

        version = QLabel("FRIDAY CORE 0.2.0")
        version.setObjectName("brandSubtitle")
        layout.addWidget(version)

        root.addWidget(sidebar)

    def _connect_signals(self) -> None:
        self.assistant_page.send_text_requested.connect(self.send_message_text)
        self.assistant_page.mic_toggled.connect(self.toggle_voice_interaction)
        self.assistant_page.interrupt_speaking_requested.connect(self.interrupt_speech)
        self.assistant_page.clear_history_requested.connect(self.clear_active_conversation)
        self.assistant_page.new_conversation_requested.connect(self.start_new_conversation)
        self.assistant_page.persona_changed.connect(self._on_quick_persona_changed)
        self.assistant_page.tone_changed.connect(self._on_quick_tone_changed)
        self.assistant_page.continuous_toggled.connect(self._on_quick_continuous_changed)
        self.assistant_page.auto_speak_toggled.connect(self._on_quick_auto_speak_changed)

        self.dashboard_page.refresh_button.clicked.connect(self.refresh_health)
        self.dashboard_page.rescan_catalog_requested.connect(self._rescan_catalog_from_dashboard)

        self.knowledge_page.conversation_activated.connect(self._switch_to_conversation)
        self.knowledge_page.status_message.connect(
            lambda msg: self.statusBar().showMessage(msg, 4000)
        )

        self.integrations_page.status_message.connect(
            lambda msg: self.statusBar().showMessage(msg, 4000)
        )

        self.settings_page.save_requested.connect(self._save_preferences)
        self.settings_page.test_voice_requested.connect(self._test_voice)

    def _populate_initial_state(self) -> None:
        voices = (
            self.voice_assistant.list_voices()
            if self.voice_assistant is not None
            and callable(getattr(self.voice_assistant, "list_voices", None))
            else []
        )
        input_devices = []
        if self.voice_assistant is not None:
            stt = getattr(self.voice_assistant, "speech_to_text", None)
            capture = getattr(stt, "audio_capture", None)
            if capture is not None and callable(getattr(capture, "list_input_devices", None)):
                input_devices = capture.list_input_devices()

        self.settings_page.populate_options(
            voices=voices,
            input_devices=input_devices,
            ai_provider=getattr(self.assistant, "ai_provider", None),
            voice_enabled=self.voice_assistant is not None,
        )

        self._apply_preferences(self.preferences, persist=False)
        self._load_active_conversation_history()

        self.knowledge_page.bind_services(
            conversation_manager=self.conversation_manager,
            memory_repository=self.memory_repository,
        )
        self.integrations_page.bind_services(
            registry=self.services.get("application_registry") if self.services.has("application_registry") else None,
            catalog=self.services.get("application_catalog") if self.services.has("application_catalog") else None,
            executor=self.services.get("command_executor") if self.services.has("command_executor") else None,
            assistant=self.assistant,
            voice_assistant=self.voice_assistant,
        )

    def _apply_preferences(
        self,
        prefs: AssistantPreferences,
        *,
        persist: bool,
    ) -> None:
        if persist:
            self.preferences = self.preferences_manager.save(prefs)
        else:
            self.preferences = prefs

        self.preferences_manager.apply_to_services(
            self.preferences,
            assistant=self.assistant,
            voice_assistant=self.voice_assistant,
        )

        self.brand_label.setText(f"✦ {self.preferences.assistant_name.upper()}")
        self.setWindowTitle(f"{self.preferences.assistant_name} | Holographic Personal AI Assistant")
        self.assistant_page.set_assistant_name(self.preferences.assistant_name)
        self.assistant_page.set_selected_persona(self.preferences.persona)
        self.assistant_page.set_selected_tone(self.preferences.tone)
        self.assistant_page.set_voice_available(self.voice_assistant is not None)
        self.assistant_page.set_voice_toggles(
            continuous=self.preferences.voice_continuous_listening,
            auto_speak=self.preferences.voice_auto_speak,
        )
        self.assistant_page.avatar_widget.set_appearance(
            particles_enabled=self.preferences.ui_particles_enabled,
            glow_intensity=self.preferences.ui_glow_intensity,
        )
        self.settings_page.load_preferences(self.preferences)

    def _save_preferences(self, prefs: AssistantPreferences) -> None:
        self._apply_preferences(prefs, persist=True)
        self.refresh_health()
        self.statusBar().showMessage("Settings saved and applied.", 4000)

    def _on_quick_persona_changed(self, persona: str) -> None:
        self.preferences.persona = persona
        self._apply_preferences(self.preferences, persist=True)
        self.statusBar().showMessage(f"Persona updated to {persona}.", 3000)

    def _on_quick_tone_changed(self, tone: str) -> None:
        self.preferences.tone = tone
        self._apply_preferences(self.preferences, persist=True)
        self.statusBar().showMessage(f"Tone updated to {tone}.", 3000)

    def _on_quick_continuous_changed(self, enabled: bool) -> None:
        self.preferences.voice_continuous_listening = bool(enabled)
        self._apply_preferences(self.preferences, persist=True)

    def _on_quick_auto_speak_changed(self, enabled: bool) -> None:
        self.preferences.voice_auto_speak = bool(enabled)
        self._apply_preferences(self.preferences, persist=True)

    def _load_active_conversation_history(self) -> None:
        if self.conversation_manager is None:
            return
        try:
            history = self.conversation_manager.get_history()
            self.assistant_page.load_messages(
                [(msg.role, msg.content) for msg in history]
            )
        except Exception:
            self.assistant_page.clear_chat_display()

    def _switch_to_conversation(self, conversation_id: str) -> None:
        if self.conversation_manager is None or self.active_worker is not None:
            return
        self.conversation_manager.switch_conversation(conversation_id)
        self._load_active_conversation_history()
        self.show_page(0, "Assistant")
        self.statusBar().showMessage("Switched active conversation.", 3000)

    def start_new_conversation(self) -> None:
        if self.conversation_manager is None or self.active_worker is not None:
            return
        self.conversation_manager.start_conversation()
        self.assistant_page.clear_chat_display()
        self.knowledge_page.refresh()
        self.statusBar().showMessage("Started a new conversation.", 3000)

    def clear_active_conversation(self) -> None:
        if self.conversation_manager is None or self.active_worker is not None:
            return
        self.conversation_manager.clear_active_conversation()
        self.conversation_manager.start_conversation()
        self.assistant_page.clear_chat_display()
        self.knowledge_page.refresh()
        self.statusBar().showMessage("Conversation history cleared.", 3000)

    def show_page(self, index: int, name: str) -> None:
        self.pages.setCurrentIndex(index)
        for key, button in self.nav_buttons.items():
            button.setObjectName("activeNav" if key == name else "")
            button.style().unpolish(button)
            button.style().polish(button)

        if name == "Dashboard":
            self.refresh_health()
        elif name == "Knowledge":
            self.knowledge_page.refresh()
        elif name == "Integrations":
            self.integrations_page.refresh()

    # ---------------- TEXT INTERACTION ----------------

    def send_message_text(self, message: str) -> None:
        clean = message.strip()
        if not clean or self.active_worker is not None:
            return

        if self.assistant is None:
            self.assistant_page.set_avatar_state(
                AvatarState.ERROR,
                "Assistant service is unavailable.",
            )
            return

        self.assistant_page.append_message("You", clean)
        self.assistant_page.set_avatar_state(AvatarState.THINKING)

        worker = TextInteractionWorker(
            self.assistant,
            clean,
            voice_assistant=self.voice_assistant,
            speak_response=self.preferences.voice_auto_speak,
        )
        self.active_worker = worker

        worker.response_ready.connect(self._on_text_response_ready)
        worker.speaking_started.connect(
            lambda: self.assistant_page.set_avatar_state(AvatarState.SPEAKING)
        )
        worker.speech_word.connect(
            self.assistant_page.avatar_widget.pulse_speech_word
        )
        worker.speaking_finished.connect(self._on_speaking_finished)
        worker.error_occurred.connect(self._on_worker_error)
        worker.finished.connect(self._cleanup_worker)
        worker.start()

    def _on_text_response_ready(self, response: str) -> None:
        self.assistant_page.append_message(
            self.preferences.assistant_name,
            response,
        )
        self.knowledge_page.refresh()
        self.statusBar().showMessage("Response ready.", 3000)

    # ---------------- VOICE INTERACTION ----------------

    def toggle_voice_interaction(self) -> None:
        if isinstance(self.active_worker, VoiceInteractionWorker):
            self.active_worker.request_stop()
            self.statusBar().showMessage("Stopping microphone...", 2500)
            return

        if self.active_worker is not None:
            return

        if self.voice_assistant is None:
            self.assistant_page.set_avatar_state(
                AvatarState.ERROR,
                "Voice assistant is not configured or unavailable.",
            )
            return

        self.assistant_page.set_avatar_state(AvatarState.LISTENING)
        worker = VoiceInteractionWorker(
            self.voice_assistant,
            continuous=self.preferences.voice_continuous_listening,
            silence_duration=self.preferences.voice_silence_duration,
            silence_threshold=self.preferences.voice_silence_threshold,
            auto_speak=self.preferences.voice_auto_speak,
        )
        self.active_worker = worker

        worker.state_changed.connect(self._on_voice_state_changed)
        worker.audio_level.connect(
            self.assistant_page.avatar_widget.set_audio_level
        )
        worker.speech_detected.connect(
            lambda: self.statusBar().showMessage("Speech detected...", 2500)
        )
        worker.recognized.connect(self._on_speech_recognized)
        worker.response_ready.connect(self._on_voice_response_ready)
        worker.speech_word.connect(
            self.assistant_page.avatar_widget.pulse_speech_word
        )
        worker.empty_recognition.connect(self._on_empty_recognition)
        worker.error_occurred.connect(self._on_worker_error)
        worker.finished.connect(self._cleanup_worker)
        worker.start()

    def interrupt_speech(self) -> None:
        if isinstance(self.active_worker, VoiceInteractionWorker):
            self.active_worker.interrupt_speaking()
        elif isinstance(self.active_worker, (TextInteractionWorker, TestVoiceWorker)):
            self.active_worker.request_stop()
        elif self.voice_assistant is not None:
            try:
                self.voice_assistant.stop()
            except Exception:
                pass
        self.statusBar().showMessage("Speech interrupted.", 2500)

    def _on_voice_state_changed(self, state_name: str) -> None:
        self.assistant_page.set_avatar_state(state_name)

    def _on_speech_recognized(self, text: str) -> None:
        self.assistant_page.append_message("You", text, tag="voice")
        self.statusBar().showMessage(f"Recognized: {text}", 4000)

    def _on_voice_response_ready(self, result: Any) -> None:
        if getattr(result, "response_text", ""):
            tag = (
                "automation"
                if getattr(result, "interaction_type", "") == "automation"
                else "voice"
            )
            self.assistant_page.append_message(
                self.preferences.assistant_name,
                result.response_text,
                tag=tag,
            )
            self.knowledge_page.refresh()

    def _on_empty_recognition(self) -> None:
        self.statusBar().showMessage(
            "No clear speech detected. Click Start Listening to try again.",
            4000,
        )

    def _test_voice(self, prefs: AssistantPreferences) -> None:
        if self.voice_assistant is None or self.active_worker is not None:
            return

        # Apply draft settings so user hears the exact selected voice, speed, and volume.
        self.preferences_manager.apply_to_services(
            prefs,
            assistant=self.assistant,
            voice_assistant=self.voice_assistant,
        )
        sample = (
            f"Hello! I am {prefs.assistant_name}. "
            "All holographic and voice systems are online."
        )
        self.assistant_page.set_avatar_state(AvatarState.SPEAKING, "Testing selected voice...")

        worker = TestVoiceWorker(self.voice_assistant, sample)
        self.active_worker = worker
        worker.speech_word.connect(
            self.assistant_page.avatar_widget.pulse_speech_word
        )
        worker.finished_ok.connect(
            lambda: self.statusBar().showMessage("Voice test finished.", 3000)
        )
        worker.error_occurred.connect(self._on_worker_error)
        worker.finished.connect(self._cleanup_worker)
        worker.start()

    def _on_speaking_finished(self) -> None:
        if self.assistant_page.avatar_widget.state != AvatarState.ERROR:
            self.assistant_page.set_avatar_state(AvatarState.IDLE)

    def _on_worker_error(self, error_text: str) -> None:
        self.assistant_page.set_avatar_state(AvatarState.ERROR, error_text)
        self.statusBar().showMessage(f"Error: {error_text}", 7000)

    def _cleanup_worker(self) -> None:
        worker = self.active_worker
        self.active_worker = None
        if self.assistant_page.avatar_widget.state != AvatarState.ERROR:
            self.assistant_page.set_avatar_state(AvatarState.IDLE)
        self.assistant_page.message_input.setFocus()
        if worker is not None:
            worker.deleteLater()

    # ---------------- TELEMETRY & SHUTDOWN ----------------

    def _rescan_catalog_from_dashboard(self) -> None:
        self.integrations_page.refresh_catalog()
        self.refresh_health()
        self.statusBar().showMessage("Application catalog rescanned.", 3000)

    def _update_clock(self) -> None:
        self.assistant_page.clock_label.setText(
            datetime.now().strftime("%a, %d %b  •  %I:%M %p")
        )

    def refresh_health(self) -> None:
        try:
            result = self.health_monitor.run_checks()
            healthy = result["status"] == "healthy"
            self.assistant_page.online_badge.setText(
                "● ONLINE" if healthy else "● DEGRADED"
            )
            self.assistant_page.online_badge.setObjectName(
                "statusOnline" if healthy else "statusOffline"
            )
            self.assistant_page.online_badge.style().unpolish(self.assistant_page.online_badge)
            self.assistant_page.online_badge.style().polish(self.assistant_page.online_badge)

            self.sidebar_ai_status.setText(
                "AI: Connected"
                if getattr(self.assistant, "ai_provider", None) is not None
                else "AI: Not configured"
            )
            self.sidebar_voice_status.setText(
                "Voice: Ready"
                if self.voice_assistant is not None
                else "Voice: Disabled"
            )
            self.sidebar_memory_status.setText(
                "Memory: Active"
                if self.memory_repository is not None
                else "Memory: Unavailable"
            )

            self.dashboard_page.update_telemetry(
                health_result=result,
                services=self.services,
                assistant=self.assistant,
                voice_assistant=self.voice_assistant,
            )
        except Exception as exc:
            self.statusBar().showMessage(f"Health refresh failed: {exc}", 5000)

    def closeEvent(self, event) -> None:
        self.clock_timer.stop()
        self.assistant_page.avatar_widget.stop_animations()

        worker = self.active_worker
        if worker is not None and worker.isRunning():
            worker.request_stop()
            worker.wait(1500)

        if self.voice_assistant is not None:
            try:
                self.voice_assistant.stop()
            except Exception:
                pass

        event.accept()
