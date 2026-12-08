from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.automation.command_router import NaturalLanguageCommandRouter
from app.automation.models import ActionRequest


class IntegrationsPage(QWidget):
    """Display real installed applications, approved websites, and active service status."""

    status_message = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._registry: Any = None
        self._catalog: Any = None
        self._executor: Any = None
        self._assistant: Any = None
        self._voice_assistant: Any = None
        self._all_apps: list[tuple[str, str, str]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        heading = QLabel("Integrations & Automation Catalog")
        heading.setObjectName("pageHeading")
        subtitle = QLabel(
            "Verified applications, approved HTTPS websites, and live service bindings—no simulated connections."
        )
        subtitle.setObjectName("pageSubtitle")
        title_box.addWidget(heading)
        title_box.addWidget(subtitle)

        self.refresh_button = QPushButton("↻  Refresh Catalog")
        self.refresh_button.setObjectName("primary")
        self.refresh_button.clicked.connect(self.refresh_catalog)

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.refresh_button)
        root.addLayout(header)

        # Service integration summary bar
        status_panel = QFrame()
        status_panel.setObjectName("glassPanel")
        status_layout = QVBoxLayout(status_panel)
        status_layout.setContentsMargins(16, 12, 16, 12)
        status_layout.setSpacing(6)
        st_title = QLabel("ACTIVE SYSTEM INTEGRATIONS")
        st_title.setObjectName("sectionTitle")
        self.integration_status_label = QLabel("Inspecting registered providers...")
        self.integration_status_label.setWordWrap(True)
        self.integration_status_label.setStyleSheet("color: #CFE4FF; background: transparent;")
        status_layout.addWidget(st_title)
        status_layout.addWidget(self.integration_status_label)
        root.addWidget(status_panel)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(8)

        # LEFT: Applications
        app_panel = QFrame()
        app_panel.setObjectName("glassPanel")
        app_layout = QVBoxLayout(app_panel)
        app_layout.setContentsMargins(16, 14, 16, 14)
        app_layout.setSpacing(10)

        app_title = QLabel("INSTALLED & REGISTERED APPLICATIONS")
        app_title.setObjectName("sectionTitle")
        app_layout.addWidget(app_title)

        self.app_filter = QLineEdit()
        self.app_filter.setPlaceholderText("Filter applications...")
        self.app_filter.textChanged.connect(self._apply_app_filter)
        app_layout.addWidget(self.app_filter)

        self.app_list = QListWidget()
        app_layout.addWidget(self.app_list, 1)

        self.launch_app_btn = QPushButton("▶  Launch Selected Application")
        self.launch_app_btn.setObjectName("primary")
        self.launch_app_btn.clicked.connect(self._launch_selected_app)
        app_layout.addWidget(self.launch_app_btn)

        # RIGHT: Approved Websites
        web_panel = QFrame()
        web_panel.setObjectName("glassPanel")
        web_layout = QVBoxLayout(web_panel)
        web_layout.setContentsMargins(16, 14, 16, 14)
        web_layout.setSpacing(10)

        web_title = QLabel("APPROVED WEBSITES")
        web_title.setObjectName("sectionTitle")
        web_layout.addWidget(web_title)

        self.web_list = QListWidget()
        web_layout.addWidget(self.web_list, 1)

        self.launch_web_btn = QPushButton("◎  Open Selected Website")
        self.launch_web_btn.setObjectName("primary")
        self.launch_web_btn.clicked.connect(self._launch_selected_website)
        web_layout.addWidget(self.launch_web_btn)

        splitter.addWidget(app_panel)
        splitter.addWidget(web_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        root.addWidget(splitter, 1)

    def bind_services(
        self,
        *,
        registry: Any,
        catalog: Any,
        executor: Any,
        assistant: Any,
        voice_assistant: Any,
    ) -> None:
        self._registry = registry
        self._catalog = catalog
        self._executor = executor
        self._assistant = assistant
        self._voice_assistant = voice_assistant
        self.refresh()

    def refresh_catalog(self) -> None:
        if self._catalog is not None:
            try:
                self._catalog.refresh()
            except Exception:
                pass
        self.refresh()
        self.status_message.emit("Application catalog refreshed.")

    def refresh(self) -> None:
        ai_on = getattr(self._assistant, "ai_provider", None) is not None
        voice_on = self._voice_assistant is not None
        self.integration_status_label.setText(
            f"• AI Provider: {'Connected (' + type(self._assistant.ai_provider).__name__ + ')' if ai_on else 'Not Configured'}\n"
            f"• Voice Recognition & Synthesis: {'Connected (Vosk + pyttsx3)' if voice_on else 'Disabled / Unavailable'}\n"
            f"• Application Executor: {'Ready (Allowlist Enforced)' if self._executor is not None else 'Unavailable'}"
        )

        self._all_apps = []
        seen_names: set[str] = set()
        if self._registry is not None:
            for app_def in self._registry.list_applications():
                label = f"{app_def.display_name}  [registered: {app_def.app_id}]"
                self._all_apps.append((label, app_def.app_id, app_def.display_name.lower()))
                seen_names.add(app_def.display_name.lower())

        if self._catalog is not None:
            for disc in self._catalog.list_applications():
                if disc.display_name.lower() in seen_names:
                    continue
                label = f"{disc.display_name}  [Start Menu]"
                self._all_apps.append((label, disc.display_name, disc.display_name.lower()))

        self._apply_app_filter()

        self.web_list.clear()
        seen_urls: set[str] = set()
        for alias, url in NaturalLanguageCommandRouter.WEBSITE_ALIASES.items():
            if url in seen_urls:
                continue
            seen_urls.add(url)
            item = QListWidgetItem(f"{alias.title()}  —  {url}")
            item.setData(Qt.ItemDataRole.UserRole, url)
            self.web_list.addItem(item)

        spotify_url = "https://open.spotify.com"
        if spotify_url not in seen_urls:
            item = QListWidgetItem(f"Spotify Web  —  {spotify_url}")
            item.setData(Qt.ItemDataRole.UserRole, spotify_url)
            self.web_list.addItem(item)

    def _apply_app_filter(self) -> None:
        query = self.app_filter.text().strip().lower()
        self.app_list.clear()
        for label, target, search_key in self._all_apps:
            if query and query not in search_key and query not in label.lower():
                continue
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, target)
            self.app_list.addItem(item)

    def _launch_selected_app(self) -> None:
        item = self.app_list.currentItem()
        if item is None or self._executor is None:
            return
        app_id = item.data(Qt.ItemDataRole.UserRole)
        result = self._executor.execute(
            ActionRequest(action="application.open", parameters={"app_id": app_id})
        )
        self.status_message.emit(result.message)

    def _launch_selected_website(self) -> None:
        item = self.web_list.currentItem()
        if item is None or self._executor is None:
            return
        url = item.data(Qt.ItemDataRole.UserRole)
        result = self._executor.execute(
            ActionRequest(action="website.open", parameters={"url": url})
        )
        self.status_message.emit(result.message)
