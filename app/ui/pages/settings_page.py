from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from app.core.config import settings
from app.core.preferences import AssistantPreferences


class SettingsPage(QWidget):
    """Persistent personalization, female voice selection, mic VAD, and appearance settings."""

    save_requested = Signal(object)
    test_voice_requested = Signal(object)

    LANGUAGES = (
        ("English (India)", "en-IN"),
        ("English (United States)", "en-US"),
        ("English (United Kingdom)", "en-GB"),
    )

    SENSITIVITIES = (
        ("High (Quiet Room)", 0.008),
        ("Normal (Recommended)", 0.015),
        ("Low (Noisy Environment)", 0.032),
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._voice_available = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        heading = QLabel("Settings & Personalization")
        heading.setObjectName("pageHeading")
        subtitle = QLabel(
            "Configure FRIDAY's voice, speech recognition sensitivity, personality, and holographic display."
        )
        subtitle.setObjectName("pageSubtitle")
        title_box.addWidget(heading)
        title_box.addWidget(subtitle)

        self.save_button = QPushButton("✓  Save Settings")
        self.save_button.setObjectName("primary")
        self.save_button.clicked.connect(self._emit_save)

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.save_button)
        root.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 4, 0)
        body_layout.setSpacing(14)

        grid = QGridLayout()
        grid.setSpacing(14)

        # ---- Identity & Personality ----
        identity_panel, id_layout = self._panel("Assistant Identity & Personality")
        self.name_input = QLineEdit("FRIDAY")
        self.persona_combo = QComboBox()
        self.persona_combo.addItems([
            "Personal Assistant",
            "Executive Assistant",
            "Study Companion",
            "Creative Partner",
        ])
        self.tone_combo = QComboBox()
        self.tone_combo.addItems(["Friendly", "Professional", "Formal"])
        self.language_combo = QComboBox()
        for label, code in self.LANGUAGES:
            self.language_combo.addItem(label, code)

        id_layout.addWidget(QLabel("Assistant Name"))
        id_layout.addWidget(self.name_input)
        id_layout.addWidget(QLabel("Active Persona"))
        id_layout.addWidget(self.persona_combo)
        id_layout.addWidget(QLabel("Tone of Voice"))
        id_layout.addWidget(self.tone_combo)
        id_layout.addWidget(QLabel("Language"))
        id_layout.addWidget(self.language_combo)
        id_layout.addStretch()

        # ---- Female Voice Synthesis ----
        voice_panel, voice_layout = self._panel("Voice Synthesis (Female TTS)")
        self.voice_combo = QComboBox()
        self.voice_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.voice_combo.setMinimumContentsLength(18)

        rate_row = QHBoxLayout()
        self.rate_label = QLabel("Speech Speed: 175 WPM")
        self.rate_slider = QSlider(Qt.Orientation.Horizontal)
        self.rate_slider.setRange(100, 260)
        self.rate_slider.setValue(175)
        self.rate_slider.valueChanged.connect(
            lambda v: self.rate_label.setText(f"Speech Speed: {v} WPM")
        )
        rate_row.addWidget(self.rate_label)

        vol_row = QHBoxLayout()
        self.volume_label = QLabel("Voice Volume: 100%")
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(100)
        self.volume_slider.valueChanged.connect(
            lambda v: self.volume_label.setText(f"Voice Volume: {v}%")
        )
        vol_row.addWidget(self.volume_label)

        self.auto_speak_check = QCheckBox("Speak assistant responses aloud")
        self.auto_speak_check.setChecked(True)

        self.test_voice_button = QPushButton("♫  Test Selected Voice")
        self.test_voice_button.setObjectName("primary")
        self.test_voice_button.clicked.connect(
            lambda: self.test_voice_requested.emit(self.collect_preferences())
        )

        self.voice_note_label = QLabel("")
        self.voice_note_label.setWordWrap(True)
        self.voice_note_label.setObjectName("pageSubtitle")

        voice_layout.addWidget(QLabel("Installed Windows Voice"))
        voice_layout.addWidget(self.voice_combo)
        voice_layout.addLayout(rate_row)
        voice_layout.addWidget(self.rate_slider)
        voice_layout.addLayout(vol_row)
        voice_layout.addWidget(self.volume_slider)
        voice_layout.addWidget(self.auto_speak_check)
        voice_layout.addWidget(self.test_voice_button)
        voice_layout.addWidget(self.voice_note_label)
        voice_layout.addStretch()

        # ---- Microphone & VAD ----
        mic_panel, mic_layout = self._panel("Microphone & Voice Activity Detection")
        self.mic_device_combo = QComboBox()
        self.mic_device_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.mic_device_combo.setMinimumContentsLength(18)
        self.continuous_check = QCheckBox("Continuous listening mode after each reply")

        sil_row = QHBoxLayout()
        self.silence_label = QLabel("Silence Timeout: 1.2s")
        self.silence_slider = QSlider(Qt.Orientation.Horizontal)
        self.silence_slider.setRange(5, 30)  # 0.5s to 3.0s
        self.silence_slider.setValue(12)
        self.silence_slider.valueChanged.connect(
            lambda v: self.silence_label.setText(f"Silence Timeout: {v / 10:.1f}s")
        )
        sil_row.addWidget(self.silence_label)

        self.sensitivity_combo = QComboBox()
        for label, threshold in self.SENSITIVITIES:
            self.sensitivity_combo.addItem(label, threshold)
        self.sensitivity_combo.setCurrentIndex(1)

        mic_layout.addWidget(QLabel("Input Device"))
        mic_layout.addWidget(self.mic_device_combo)
        mic_layout.addWidget(self.continuous_check)
        mic_layout.addLayout(sil_row)
        mic_layout.addWidget(self.silence_slider)
        mic_layout.addWidget(QLabel("Microphone Sensitivity"))
        mic_layout.addWidget(self.sensitivity_combo)
        mic_layout.addStretch()

        # ---- Appearance & AI Status ----
        appear_panel, appear_layout = self._panel("Appearance & AI Provider Status")
        self.particles_check = QCheckBox("Enable holographic floating particles")
        self.particles_check.setChecked(True)

        self.glow_label = QLabel("Holographic Glow Intensity: 85%")
        self.glow_slider = QSlider(Qt.Orientation.Horizontal)
        self.glow_slider.setRange(20, 100)
        self.glow_slider.setValue(85)
        self.glow_slider.valueChanged.connect(
            lambda v: self.glow_label.setText(f"Holographic Glow Intensity: {v}%")
        )

        self.ai_status_label = QLabel("")
        self.ai_status_label.setWordWrap(True)
        self.ai_status_label.setStyleSheet(
            "color: #CFE4FF; background: rgba(8, 16, 36, 0.65); "
            "border: 1px solid rgba(56, 189, 248, 0.2); border-radius: 10px; padding: 10px;"
        )

        appear_layout.addWidget(self.particles_check)
        appear_layout.addWidget(self.glow_label)
        appear_layout.addWidget(self.glow_slider)
        appear_layout.addSpacing(8)
        appear_layout.addWidget(QLabel("Configured AI Provider"))
        appear_layout.addWidget(self.ai_status_label)
        appear_layout.addStretch()

        grid.addWidget(identity_panel, 0, 0)
        grid.addWidget(voice_panel, 0, 1)
        grid.addWidget(mic_panel, 1, 0)
        grid.addWidget(appear_panel, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        body_layout.addLayout(grid)
        body_layout.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

    @staticmethod
    def _panel(title: str) -> tuple[QFrame, QVBoxLayout]:
        panel = QFrame()
        panel.setObjectName("glassPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
        lbl = QLabel(title.upper())
        lbl.setObjectName("sectionTitle")
        layout.addWidget(lbl)
        return panel, layout

    def populate_options(
        self,
        *,
        voices: list[Any],
        input_devices: list[dict[str, Any]],
        ai_provider: Any,
        voice_enabled: bool,
    ) -> None:
        self._voice_available = voice_enabled

        self.voice_combo.clear()
        if voices:
            for v in voices:
                lang = f" [{', '.join(v.languages)}]" if v.languages else ""
                gender = f" ({v.gender.title()})" if v.gender != "unknown" else ""
                self.voice_combo.addItem(f"{v.name}{gender}{lang}", v.voice_id)
            self.voice_note_label.setText(
                f"{len(voices)} installed SAPI5 voice(s) detected. Female voice prioritized by default."
            )
        else:
            self.voice_combo.addItem("No voices detected / Voice disabled", None)
            self.voice_note_label.setText(
                "Voice synthesis is unavailable or disabled in configuration."
            )

        self.test_voice_button.setEnabled(voice_enabled)

        self.mic_device_combo.clear()
        self.mic_device_combo.addItem("System Default Microphone", None)
        for dev in input_devices:
            self.mic_device_combo.addItem(
                f"{dev['name']} (Device #{dev['index']})",
                dev["index"],
            )

        if ai_provider is not None:
            self.ai_status_label.setText(
                f"Status: Connected\n"
                f"Provider: {settings.AI_PROVIDER} ({type(ai_provider).__name__})\n"
                f"Model: {settings.AI_MODEL}\n"
                f"Endpoint: {settings.AI_BASE_URL}"
            )
        else:
            self.ai_status_label.setText(
                f"Status: Not Configured (AI_PROVIDER={settings.AI_PROVIDER})\n"
                "Set AI_PROVIDER=ollama or openai in .env to enable conversational AI."
            )

    def load_preferences(self, prefs: AssistantPreferences) -> None:
        self.name_input.setText(prefs.assistant_name)

        p_idx = self.persona_combo.findText(prefs.persona)
        if p_idx >= 0:
            self.persona_combo.setCurrentIndex(p_idx)

        t_idx = self.tone_combo.findText(prefs.tone)
        if t_idx >= 0:
            self.tone_combo.setCurrentIndex(t_idx)

        l_idx = self.language_combo.findData(prefs.language)
        if l_idx >= 0:
            self.language_combo.setCurrentIndex(l_idx)

        if prefs.voice_id:
            v_idx = self.voice_combo.findData(prefs.voice_id)
            if v_idx >= 0:
                self.voice_combo.setCurrentIndex(v_idx)
        else:
            # Prefer first female voice in combo if no specific ID saved
            for i in range(self.voice_combo.count()):
                if "(Female)" in self.voice_combo.itemText(i):
                    self.voice_combo.setCurrentIndex(i)
                    break

        self.rate_slider.setValue(prefs.voice_rate)
        self.volume_slider.setValue(int(round(prefs.voice_volume * 100)))
        self.auto_speak_check.setChecked(prefs.voice_auto_speak)
        self.continuous_check.setChecked(prefs.voice_continuous_listening)
        self.silence_slider.setValue(int(round(prefs.voice_silence_duration * 10)))

        # Pick nearest sensitivity option
        best_sens_idx = 1
        best_diff = 999.0
        for i in range(self.sensitivity_combo.count()):
            val = float(self.sensitivity_combo.itemData(i))
            if abs(val - prefs.voice_silence_threshold) < best_diff:
                best_diff = abs(val - prefs.voice_silence_threshold)
                best_sens_idx = i
        self.sensitivity_combo.setCurrentIndex(best_sens_idx)

        d_idx = self.mic_device_combo.findData(prefs.voice_input_device)
        if d_idx >= 0:
            self.mic_device_combo.setCurrentIndex(d_idx)

        self.particles_check.setChecked(prefs.ui_particles_enabled)
        self.glow_slider.setValue(prefs.ui_glow_intensity)

    def collect_preferences(self) -> AssistantPreferences:
        return AssistantPreferences(
            assistant_name=self.name_input.text().strip() or "FRIDAY",
            persona=self.persona_combo.currentText(),
            tone=self.tone_combo.currentText(),
            language=self.language_combo.currentData() or "en-IN",
            voice_id=self.voice_combo.currentData(),
            voice_rate=self.rate_slider.value(),
            voice_volume=self.volume_slider.value() / 100.0,
            voice_auto_speak=self.auto_speak_check.isChecked(),
            voice_continuous_listening=self.continuous_check.isChecked(),
            voice_silence_duration=self.silence_slider.value() / 10.0,
            voice_silence_threshold=float(self.sensitivity_combo.currentData() or 0.015),
            voice_input_device=self.mic_device_combo.currentData(),
            ui_particles_enabled=self.particles_check.isChecked(),
            ui_glow_intensity=self.glow_slider.value(),
        )

    def _emit_save(self) -> None:
        self.save_requested.emit(self.collect_preferences())
