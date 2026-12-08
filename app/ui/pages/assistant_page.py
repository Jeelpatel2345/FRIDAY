from __future__ import annotations

import html
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.ui.avatar_widget import AvatarState, HolographicAvatarWidget


def _make_panel(title: str | None = None, object_name: str = "glassPanel") -> tuple[QFrame, QVBoxLayout]:
    panel = QFrame()
    panel.setObjectName(object_name)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(8)
    if title:
        label = QLabel(title.upper())
        label.setObjectName("sectionTitle")
        layout.addWidget(label)
    return panel, layout


class AssistantPage(QWidget):
    """Main FRIDAY workspace featuring the holographic avatar and live conversation."""

    send_text_requested = Signal(str)
    mic_toggled = Signal()
    interrupt_speaking_requested = Signal()
    clear_history_requested = Signal()
    new_conversation_requested = Signal()
    persona_changed = Signal(str)
    tone_changed = Signal(str)
    continuous_toggled = Signal(bool)
    auto_speak_toggled = Signal(bool)

    SUGGESTED_COMMANDS = (
        "Open Chrome",
        "Open YouTube",
        "Open Google",
        "Open Spotify",
        "Open VS Code",
        "Open Notepad",
        "Open Calculator",
        "Open WhatsApp",
        "Search for Python tutorials",
        "Explain artificial intelligence",
    )

    PERSONAS = (
        ("Personal Assistant", "Daily tasks and automation"),
        ("Executive Assistant", "Planning and productivity"),
        ("Study Companion", "Learning and research"),
        ("Creative Partner", "Ideas and writing"),
    )

    TONES = ("Friendly", "Professional", "Formal")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._assistant_name = "FRIDAY"
        self._voice_available = False
        self._current_state = AvatarState.IDLE

        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 14)
        root.setSpacing(12)

        # Header
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.heading_label = QLabel("FRIDAY Holographic Interface")
        self.heading_label.setObjectName("pageHeading")
        self.subheading_label = QLabel(
            "Voice-enabled personal AI assistant & desktop automation"
        )
        self.subheading_label.setObjectName("pageSubtitle")
        title_box.addWidget(self.heading_label)
        title_box.addWidget(self.subheading_label)

        self.clock_label = QLabel("--:--")
        self.clock_label.setObjectName("pageSubtitle")

        self.online_badge = QLabel("● ONLINE")
        self.online_badge.setObjectName("statusOnline")

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.clock_label)
        header.addSpacing(12)
        header.addWidget(self.online_badge)
        root.addLayout(header)

        # Responsive 3-column splitter: Left Controls | Center Hologram | Right Conversation
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(8)
        splitter.setChildrenCollapsible(False)

        # ---------------- LEFT COLUMN ----------------
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_container = QWidget()
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 4, 0)
        left_layout.setSpacing(10)

        persona_panel, persona_layout = _make_panel("Persona")
        self.persona_buttons: dict[str, QPushButton] = {}
        for name, desc in self.PERSONAS:
            btn = QPushButton(f"✦  {name}\n    {desc}")
            btn.setCheckable(True)
            btn.setChecked(name == "Personal Assistant")
            btn.clicked.connect(lambda _=False, n=name: self._on_persona_clicked(n))
            self.persona_buttons[name] = btn
            persona_layout.addWidget(btn)
        left_layout.addWidget(persona_panel)

        tone_panel, tone_layout = _make_panel("Tone of Voice")
        tone_row = QHBoxLayout()
        tone_row.setSpacing(5)
        self.tone_buttons: dict[str, QPushButton] = {}
        for tone in self.TONES:
            btn = QPushButton(tone)
            btn.setCheckable(True)
            btn.setChecked(tone == "Friendly")
            btn.setStyleSheet("text-align: center; padding: 7px 4px; font-size: 12px;")
            btn.clicked.connect(lambda _=False, t=tone: self._on_tone_clicked(t))
            self.tone_buttons[tone] = btn
            tone_row.addWidget(btn)
        tone_layout.addLayout(tone_row)
        left_layout.addWidget(tone_panel)

        cmd_panel, cmd_layout = _make_panel("Suggested Commands")
        for command in self.SUGGESTED_COMMANDS:
            btn = QPushButton(f"▶  {command}")
            btn.setObjectName("chip")
            btn.clicked.connect(lambda _=False, text=command: self._trigger_example(text))
            cmd_layout.addWidget(btn)
        left_layout.addWidget(cmd_panel)
        left_layout.addStretch()

        left_scroll.setWidget(left_container)
        left_scroll.setMinimumWidth(268)
        left_scroll.setMaximumWidth(350)

        # ---------------- CENTER COLUMN (HOLOGRAPHIC AVATAR) ----------------
        stage_panel, stage_layout = _make_panel(object_name="heroStage")
        stage_panel.setMinimumWidth(360)

        stage_top = QHBoxLayout()
        self.avatar_title = QLabel("✦  FRIDAY DIGITAL CORE")
        self.avatar_title.setStyleSheet(
            "color: #7DD3FC; font-size: 13px; font-weight: 700; letter-spacing: 2px; background: transparent;"
        )
        self.state_pill = QLabel("● IDLE")
        self.state_pill.setStyleSheet(
            "color: #34D399; font-size: 11px; font-weight: 700; "
            "background: rgba(16, 185, 129, 0.14); border: 1px solid rgba(52, 211, 153, 0.4); "
            "border-radius: 9px; padding: 3px 10px;"
        )
        stage_top.addWidget(self.avatar_title)
        stage_top.addStretch()
        stage_top.addWidget(self.state_pill)
        stage_layout.addLayout(stage_top)

        self.avatar_widget = HolographicAvatarWidget()
        stage_layout.addWidget(self.avatar_widget, 1)

        self.greeting_label = QLabel("Hello! I'm FRIDAY. How can I assist you today?")
        self.greeting_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.greeting_label.setWordWrap(True)
        self.greeting_label.setStyleSheet(
            "color: #CFE4FF; font-size: 14px; font-weight: 600; background: transparent; padding: 2px 8px;"
        )
        stage_layout.addWidget(self.greeting_label)

        self.feedback_banner = QLabel("")
        self.feedback_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.feedback_banner.setWordWrap(True)
        self.feedback_banner.setVisible(False)
        stage_layout.addWidget(self.feedback_banner)

        # Live operational state badges (driven strictly by real AvatarState)
        badges_row = QHBoxLayout()
        badges_row.setSpacing(8)
        self.state_badges: dict[AvatarState, QLabel] = {}
        for st, text in (
            (AvatarState.LISTENING, "◉ LISTENING"),
            (AvatarState.THINKING, "◈ THINKING"),
            (AvatarState.SPEAKING, "♫ SPEAKING"),
        ):
            badge = QLabel(text)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.state_badges[st] = badge
            badges_row.addWidget(badge)
        stage_layout.addLayout(badges_row)

        # Voice controls bar inside stage
        voice_bar = QHBoxLayout()
        voice_bar.setSpacing(8)
        self.mic_button = QPushButton("🎙  Start Listening")
        self.mic_button.setObjectName("micIdle")
        self.mic_button.setMinimumHeight(44)
        self.mic_button.clicked.connect(self.mic_toggled.emit)

        self.stop_speaking_button = QPushButton("■  Stop Voice")
        self.stop_speaking_button.setObjectName("danger")
        self.stop_speaking_button.setMinimumHeight(40)
        self.stop_speaking_button.setVisible(False)
        self.stop_speaking_button.clicked.connect(self.interrupt_speaking_requested.emit)

        self.continuous_checkbox = QCheckBox("Continuous")
        self.continuous_checkbox.toggled.connect(self.continuous_toggled.emit)

        self.auto_speak_checkbox = QCheckBox("Speak Replies")
        self.auto_speak_checkbox.setChecked(True)
        self.auto_speak_checkbox.toggled.connect(self.auto_speak_toggled.emit)

        voice_bar.addWidget(self.mic_button, 1)
        voice_bar.addWidget(self.stop_speaking_button)
        voice_bar.addWidget(self.continuous_checkbox)
        voice_bar.addWidget(self.auto_speak_checkbox)
        stage_layout.addLayout(voice_bar)

        # ---------------- RIGHT COLUMN (CONVERSATION) ----------------
        chat_panel, chat_layout = _make_panel()
        chat_panel.setMinimumWidth(300)

        chat_header = QHBoxLayout()
        chat_title = QLabel("CONVERSATION")
        chat_title.setObjectName("sectionTitle")
        self.new_chat_button = QPushButton("+ New")
        self.new_chat_button.setObjectName("chip")
        self.new_chat_button.clicked.connect(self.new_conversation_requested.emit)
        self.clear_chat_button = QPushButton("Clear")
        self.clear_chat_button.setObjectName("chip")
        self.clear_chat_button.clicked.connect(self.clear_history_requested.emit)

        chat_header.addWidget(chat_title)
        chat_header.addStretch()
        chat_header.addWidget(self.new_chat_button)
        chat_header.addWidget(self.clear_chat_button)
        chat_layout.addLayout(chat_header)

        self.chat_display = QTextBrowser()
        self.chat_display.setOpenExternalLinks(False)
        chat_layout.addWidget(self.chat_display, 1)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.message_input = QLineEdit()
        self.message_input.setPlaceholderText("Ask FRIDAY anything or give a command...")
        self.message_input.setMinimumHeight(40)
        self.message_input.returnPressed.connect(self._emit_message)

        self.send_button = QPushButton("Send ➤")
        self.send_button.setObjectName("primary")
        self.send_button.setMinimumHeight(40)
        self.send_button.clicked.connect(self._emit_message)

        input_row.addWidget(self.message_input, 1)
        input_row.addWidget(self.send_button)
        chat_layout.addLayout(input_row)

        splitter.addWidget(left_scroll)
        splitter.addWidget(stage_panel)
        splitter.addWidget(chat_panel)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 5)
        splitter.setStretchFactor(2, 4)

        root.addWidget(splitter, 1)
        self.set_avatar_state(AvatarState.IDLE)

    def _on_persona_clicked(self, persona: str) -> None:
        self.set_selected_persona(persona)
        self.persona_changed.emit(persona)

    def _on_tone_clicked(self, tone: str) -> None:
        self.set_selected_tone(tone)
        self.tone_changed.emit(tone)

    def _trigger_example(self, command: str) -> None:
        self.message_input.setText(command)
        self._emit_message()

    def _emit_message(self) -> None:
        text = self.message_input.text().strip()
        if not text:
            return
        self.message_input.clear()
        self.send_text_requested.emit(text)

    def set_selected_persona(self, persona: str) -> None:
        for name, btn in self.persona_buttons.items():
            btn.setChecked(name == persona)

    def set_selected_tone(self, tone: str) -> None:
        for name, btn in self.tone_buttons.items():
            btn.setChecked(name == tone)

    def set_assistant_name(self, name: str) -> None:
        clean = name.strip() if name and name.strip() else "FRIDAY"
        self._assistant_name = clean
        self.avatar_title.setText(f"✦  {clean.upper()} DIGITAL CORE")
        if self._current_state == AvatarState.IDLE:
            self.greeting_label.setText(
                f"Hello! I'm {clean}. How can I assist you today?"
            )

    def set_voice_available(self, available: bool) -> None:
        self._voice_available = bool(available)
        self.mic_button.setEnabled(
            available and self._current_state in (AvatarState.IDLE, AvatarState.ERROR, AvatarState.LISTENING)
        )
        self.mic_button.setToolTip(
            "Start or stop microphone listening"
            if available
            else "Voice assistant is disabled or unavailable."
        )

    def set_voice_toggles(self, *, continuous: bool, auto_speak: bool) -> None:
        self.continuous_checkbox.blockSignals(True)
        self.continuous_checkbox.setChecked(bool(continuous))
        self.continuous_checkbox.blockSignals(False)

        self.auto_speak_checkbox.blockSignals(True)
        self.auto_speak_checkbox.setChecked(bool(auto_speak))
        self.auto_speak_checkbox.blockSignals(False)

    def set_avatar_state(self, state: AvatarState | str, message: str = "") -> None:
        if isinstance(state, str):
            state = AvatarState(state.lower())
        self._current_state = state
        self.avatar_widget.set_state(state, error_message=message)

        state_styles = {
            AvatarState.IDLE: (
                "● READY",
                "color: #34D399; background: rgba(16, 185, 129, 0.14); border: 1px solid rgba(52, 211, 153, 0.4);",
                f"Hello! I'm {self._assistant_name}. How can I assist you today?",
            ),
            AvatarState.LISTENING: (
                "◉ LISTENING",
                "color: #38BDF8; background: rgba(14, 165, 233, 0.22); border: 1px solid #38BDF8;",
                "Listening... speak naturally. I will detect when you finish.",
            ),
            AvatarState.THINKING: (
                "◈ PROCESSING",
                "color: #C4B5FD; background: rgba(139, 92, 246, 0.22); border: 1px solid #A78BFA;",
                "Analyzing your request...",
            ),
            AvatarState.SPEAKING: (
                "♫ SPEAKING",
                "color: #67E8F9; background: rgba(6, 182, 212, 0.22); border: 1px solid #22D3EE;",
                message or f"{self._assistant_name} is speaking...",
            ),
            AvatarState.ERROR: (
                "▲ ATTENTION",
                "color: #FCA5A5; background: rgba(239, 68, 68, 0.20); border: 1px solid #F87171;",
                message or "Something went wrong. Please try again.",
            ),
        }

        pill_text, pill_css, greeting_text = state_styles[state]
        self.state_pill.setText(pill_text)
        self.state_pill.setStyleSheet(
            f"{pill_css} font-size: 11px; font-weight: 700; border-radius: 9px; padding: 3px 10px;"
        )
        self.greeting_label.setText(greeting_text)

        if state == AvatarState.ERROR and message:
            self.feedback_banner.setText(message)
            self.feedback_banner.setStyleSheet(
                "color: #FECACA; background: rgba(127, 29, 29, 0.55); "
                "border: 1px solid rgba(248, 113, 113, 0.45); border-radius: 10px; padding: 6px 12px;"
            )
            self.feedback_banner.setVisible(True)
        else:
            self.feedback_banner.setVisible(False)
            self.feedback_banner.setText("")

        for badge_state, badge in self.state_badges.items():
            active = badge_state == state
            if active:
                badge.setStyleSheet(
                    "background: rgba(56, 189, 248, 0.24); border: 1px solid #38BDF8; "
                    "border-radius: 10px; padding: 7px 10px; color: #FFFFFF; font-weight: 700;"
                )
            else:
                badge.setStyleSheet(
                    "background: rgba(15, 28, 58, 0.65); border: 1px solid rgba(56, 189, 248, 0.16); "
                    "border-radius: 10px; padding: 7px 10px; color: #647B9E; font-weight: 500;"
                )

        # Update interaction controls
        if state == AvatarState.LISTENING:
            self.mic_button.setText("■  Stop Listening")
            self.mic_button.setObjectName("micActive")
            self.mic_button.setEnabled(self._voice_available)
        else:
            self.mic_button.setText("🎙  Start Listening")
            self.mic_button.setObjectName("micIdle")
            self.mic_button.setEnabled(
                self._voice_available and state in (AvatarState.IDLE, AvatarState.ERROR)
            )
        self.mic_button.style().unpolish(self.mic_button)
        self.mic_button.style().polish(self.mic_button)

        self.stop_speaking_button.setVisible(state == AvatarState.SPEAKING)
        can_type = state in (AvatarState.IDLE, AvatarState.ERROR)
        self.send_button.setEnabled(can_type)
        self.message_input.setEnabled(can_type)

    def clear_chat_display(self) -> None:
        self.chat_display.clear()

    def load_messages(self, messages: list[tuple[str, str]]) -> None:
        self.chat_display.clear()
        for role, content in messages:
            sender = "You" if role == "user" else self._assistant_name
            self.append_message(sender, content)

    def append_message(self, sender: str, message: str, *, tag: str = "") -> None:
        safe_message = html.escape(str(message)).replace("\n", "<br>")
        safe_sender = html.escape(str(sender))
        is_user = sender.lower() == "you"
        timestamp = datetime.now().strftime("%H:%M")

        if is_user:
            bg = "#2A1F5D"
            border = "#7C3AED"
            name_color = "#DDD6FE"
            align = "right"
        else:
            bg = "#102348"
            border = "#0EA5E9"
            name_color = "#7DD3FC"
            align = "left"

        tag_html = (
            f' <span style="color:#94A3B8;font-size:10px;">[{html.escape(tag)}]</span>'
            if tag
            else ""
        )

        block = (
            f'<div align="{align}" style="margin:6px 2px;">'
            f'<table cellspacing="0" cellpadding="10" '
            f'style="background-color:{bg}; border:1px solid {border}; border-radius:10px;">'
            f'<tr><td>'
            f'<span style="color:{name_color}; font-weight:700; font-size:12px;">'
            f'{safe_sender}</span>{tag_html}'
            f'<span style="color:#64748B; font-size:10px;"> &nbsp;{timestamp}</span><br>'
            f'<span style="color:#E8F1FF; font-size:13px;">{safe_message}</span>'
            f'</td></tr></table></div>'
        )
        self.chat_display.append(block)
        scrollbar = self.chat_display.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
