from __future__ import annotations

import os
import platform
from collections import deque
from datetime import datetime
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.config import settings
from app.core.paths import get_logs_directory


class DashboardPage(QWidget):
    """Developer-grade runtime telemetry, service inspector, and live log viewer."""

    rescan_catalog_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._last_services: Any = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # ---- Header ----
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        heading = QLabel("System Telemetry & Diagnostics")
        heading.setObjectName("pageHeading")
        self.runtime_meta_label = QLabel(
            f"env={settings.APP_ENV}  |  python={platform.python_version()}  |  "
            f"pid={os.getpid()}  |  last_check=--"
        )
        self.runtime_meta_label.setStyleSheet(
            "color: #7D98C4; font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 11px;"
        )
        title_box.addWidget(heading)
        title_box.addWidget(self.runtime_meta_label)

        self.rescan_apps_button = QPushButton("⟳  Rescan Apps")
        self.rescan_apps_button.setObjectName("chip")
        self.rescan_apps_button.clicked.connect(self.rescan_catalog_requested.emit)

        self.refresh_button = QPushButton("↻  Run Diagnostics")
        self.refresh_button.setObjectName("primary")

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.rescan_apps_button)
        header.addWidget(self.refresh_button)
        root.addLayout(header)

        # ---- Compact Top KPI Strip ----
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_health = self._make_kpi_tile("HEALTH")
        self.kpi_ai = self._make_kpi_tile("AI ENGINE")
        self.kpi_voice = self._make_kpi_tile("VOICE PIPELINE")
        self.kpi_storage = self._make_kpi_tile("DB & MEMORY")
        self.kpi_discovery = self._make_kpi_tile("APP DISCOVERY")

        for tile in (
            self.kpi_health["frame"],
            self.kpi_ai["frame"],
            self.kpi_voice["frame"],
            self.kpi_storage["frame"],
            self.kpi_discovery["frame"],
        ):
            kpi_row.addWidget(tile, 1)
        root.addLayout(kpi_row)

        # ---- Vertical Splitter: Tables (Top) + Log Console (Bottom) ----
        main_split = QSplitter(Qt.Orientation.Vertical)
        main_split.setHandleWidth(8)

        tables_split = QSplitter(Qt.Orientation.Horizontal)
        tables_split.setHandleWidth(8)

        # Left Table: Subsystem Health & Configuration Matrix
        diag_panel = QFrame()
        diag_panel.setObjectName("glassPanel")
        diag_layout = QVBoxLayout(diag_panel)
        diag_layout.setContentsMargins(14, 12, 14, 12)
        diag_layout.setSpacing(8)

        diag_header = QHBoxLayout()
        diag_title = QLabel("SUBSYSTEM CHECKS & CONFIGURATION")
        diag_title.setObjectName("sectionTitle")
        self.checks_summary_label = QLabel("")
        self.checks_summary_label.setStyleSheet("color: #8BA6D1; font-size: 11px;")
        diag_header.addWidget(diag_title)
        diag_header.addStretch()
        diag_header.addWidget(self.checks_summary_label)
        diag_layout.addLayout(diag_header)

        self.subsystem_table = QTableWidget(0, 3)
        self.subsystem_table.setHorizontalHeaderLabels(["SUBSYSTEM", "STATE", "RUNTIME DETAIL"])
        self._configure_table(self.subsystem_table, stretch_col=2, col_widths=(155, 85))
        diag_layout.addWidget(self.subsystem_table, 1)

        # Right Table: Service Container Inspector
        svc_panel = QFrame()
        svc_panel.setObjectName("glassPanel")
        svc_layout = QVBoxLayout(svc_panel)
        svc_layout.setContentsMargins(14, 12, 14, 12)
        svc_layout.setSpacing(8)

        svc_header = QHBoxLayout()
        svc_title = QLabel("SERVICE CONTAINER INSPECTOR")
        svc_title.setObjectName("sectionTitle")
        self.service_filter = QLineEdit()
        self.service_filter.setPlaceholderText("Filter services...")
        self.service_filter.setMaximumWidth(190)
        self.service_filter.setStyleSheet("padding: 4px 8px; font-size: 12px;")
        self.service_filter.textChanged.connect(self._populate_services_table)
        svc_header.addWidget(svc_title)
        svc_header.addStretch()
        svc_header.addWidget(self.service_filter)
        svc_layout.addLayout(svc_header)

        self.services_table = QTableWidget(0, 3)
        self.services_table.setHorizontalHeaderLabels(["SERVICE KEY", "INSTANCE CLASS", "MODULE"])
        self._configure_table(self.services_table, stretch_col=2, col_widths=(160, 175))
        svc_layout.addWidget(self.services_table, 1)

        tables_split.addWidget(diag_panel)
        tables_split.addWidget(svc_panel)
        tables_split.setStretchFactor(0, 6)
        tables_split.setStretchFactor(1, 5)

        # Bottom Panel: Live Log Tail (logs/friday.log)
        log_panel = QFrame()
        log_panel.setObjectName("glassPanel")
        log_layout = QVBoxLayout(log_panel)
        log_layout.setContentsMargins(14, 12, 14, 12)
        log_layout.setSpacing(8)

        log_header = QHBoxLayout()
        log_title = QLabel("RUNTIME LOG STREAM  (logs/friday.log)")
        log_title.setObjectName("sectionTitle")

        self.log_level_filter = QComboBox()
        self.log_level_filter.addItems(["ALL", "INFO", "WARNING", "ERROR"])
        self.log_level_filter.setStyleSheet("padding: 3px 10px; font-size: 12px;")
        self.log_level_filter.currentTextChanged.connect(self.reload_logs)

        self.reload_log_button = QPushButton("Reload Log")
        self.reload_log_button.setObjectName("chip")
        self.reload_log_button.clicked.connect(self.reload_logs)

        log_header.addWidget(log_title)
        log_header.addStretch()
        log_header.addWidget(QLabel("Level:"))
        log_header.addWidget(self.log_level_filter)
        log_header.addWidget(self.reload_log_button)
        log_layout.addLayout(log_header)

        self.log_console = QPlainTextEdit()
        self.log_console.setObjectName("logConsole")
        self.log_console.setReadOnly(True)
        self.log_console.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        log_layout.addWidget(self.log_console, 1)

        main_split.addWidget(tables_split)
        main_split.addWidget(log_panel)
        main_split.setStretchFactor(0, 5)
        main_split.setStretchFactor(1, 4)

        root.addWidget(main_split, 1)

    @staticmethod
    def _configure_table(
        table: QTableWidget,
        *,
        stretch_col: int,
        col_widths: tuple[int, ...],
    ) -> None:
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(28)
        table.setShowGrid(True)

        header = table.horizontalHeader()
        for idx, width in enumerate(col_widths):
            header.setSectionResizeMode(idx, QHeaderView.ResizeMode.Interactive)
            table.setColumnWidth(idx, width)
        header.setSectionResizeMode(stretch_col, QHeaderView.ResizeMode.Stretch)

    @staticmethod
    def _make_kpi_tile(label: str) -> dict[str, Any]:
        frame = QFrame()
        frame.setObjectName("subCard")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(2)

        lbl = QLabel(label)
        lbl.setStyleSheet(
            "color: #7D98C4; font-size: 10px; font-weight: 700; letter-spacing: 1px;"
        )
        val = QLabel("--")
        val.setStyleSheet(
            "color: #E8F1FF; font-size: 14px; font-weight: 700;"
        )
        sub = QLabel("")
        sub.setStyleSheet("color: #8BA6D1; font-size: 11px;")

        layout.addWidget(lbl)
        layout.addWidget(val)
        layout.addWidget(sub)
        return {"frame": frame, "value": val, "sub": sub}

    def update_telemetry(
        self,
        *,
        health_result: dict[str, Any],
        services: Any,
        assistant: Any,
        voice_assistant: Any,
    ) -> None:
        self._last_services = services
        now_str = datetime.now().strftime("%H:%M:%S")
        self.runtime_meta_label.setText(
            f"env={settings.APP_ENV}  |  python={platform.python_version()}  |  "
            f"pid={os.getpid()}  |  last_check={now_str}"
        )

        healthy = health_result.get("status") == "healthy"
        checks = health_result.get("checks", {})
        passed_count = sum(1 for v in checks.values() if v)
        self.checks_summary_label.setText(f"{passed_count}/{len(checks)} checks passing")

        # KPI 1: Health
        self.kpi_health["value"].setText("HEALTHY" if healthy else "DEGRADED")
        self.kpi_health["value"].setStyleSheet(
            f"color: {'#34D399' if healthy else '#F87171'}; font-size: 14px; font-weight: 700;"
        )
        self.kpi_health["sub"].setText(f"{passed_count}/{len(checks)} checks passed")

        # KPI 2: AI
        ai_provider = getattr(assistant, "ai_provider", None)
        if ai_provider is not None:
            self.kpi_ai["value"].setText(f"{settings.AI_PROVIDER.upper()} · READY")
            self.kpi_ai["sub"].setText(settings.AI_MODEL)
        else:
            self.kpi_ai["value"].setText("DISABLED")
            self.kpi_ai["sub"].setText("Automation-only mode")

        # KPI 3: Voice
        active_voice_label = "N/A"
        if voice_assistant is not None:
            voices = (
                voice_assistant.list_voices()
                if callable(getattr(voice_assistant, "list_voices", None))
                else []
            )
            synth = getattr(voice_assistant, "speech_synthesis", None)
            vid = getattr(synth, "voice_id", None)
            for v in voices:
                if v.voice_id == vid:
                    active_voice_label = f"{v.name.split('-')[0].strip()} ({v.gender})"
                    break
            self.kpi_voice["value"].setText("ACTIVE")
            self.kpi_voice["sub"].setText(
                f"{settings.VOICE_RECOGNITION_PROVIDER} · {active_voice_label}"
            )
        else:
            self.kpi_voice["value"].setText("OFFLINE")
            self.kpi_voice["sub"].setText("Voice services disabled")

        # KPI 4: Database & Memory
        db_ok = bool(checks.get("database", False))
        conv_mgr = (
            services.get("conversation_manager")
            if services.has("conversation_manager")
            else None
        )
        conv_count = len(conv_mgr.list_conversations(limit=500)) if conv_mgr is not None else 0
        mem_repo = (
            services.get("user_memory_repository")
            if services.has("user_memory_repository")
            else getattr(assistant, "user_memory_repository", None)
        )
        mem_count = 0
        if mem_repo is not None:
            try:
                mem_count = len(mem_repo.get_all())
            except Exception:
                mem_count = 0

        self.kpi_storage["value"].setText("SQLite OK" if db_ok else "SQLite ERR")
        self.kpi_storage["sub"].setText(f"{conv_count} convs · {mem_count} memories")

        # KPI 5: App Discovery
        catalog = services.get("application_catalog") if services.has("application_catalog") else None
        registry = services.get("application_registry") if services.has("application_registry") else None
        reg_count = len(registry.list_applications()) if registry is not None else 0
        disc_count = len(catalog.list_applications()) if catalog is not None else 0
        self.kpi_discovery["value"].setText(f"{reg_count + disc_count} INDEXED")
        self.kpi_discovery["sub"].setText(f"{reg_count} aliases · {disc_count} Start Menu")

        # Populate subsystem table
        rows: list[tuple[str, str, str, str]] = []
        for check_name, check_ok in checks.items():
            rows.append((
                f"health.{check_name}",
                "PASS" if check_ok else "FAIL",
                "Verified by HealthMonitor",
                "ok" if check_ok else "err",
            ))

        rows.append((
            "ai.provider",
            "ONLINE" if ai_provider is not None else "NONE",
            f"{type(ai_provider).__name__} | model={settings.AI_MODEL} | url={settings.AI_BASE_URL}"
            if ai_provider is not None
            else f"AI_PROVIDER={settings.AI_PROVIDER}",
            "ok" if ai_provider is not None else "warn",
        ))
        rows.append((
            "voice.stt",
            "READY" if voice_assistant is not None else "OFF",
            f"provider={settings.VOICE_RECOGNITION_PROVIDER} | rate={settings.VOICE_SAMPLE_RATE}Hz | lang={settings.VOICE_LANGUAGE}",
            "ok" if voice_assistant is not None else "warn",
        ))
        rows.append((
            "voice.tts",
            "READY" if voice_assistant is not None else "OFF",
            f"provider={settings.VOICE_SYNTHESIS_PROVIDER} | voice={active_voice_label}",
            "ok" if voice_assistant is not None else "warn",
        ))
        rows.append((
            "memory.sqlite",
            "READY" if db_ok else "FAIL",
            f"conversations={conv_count} | user_memories={mem_count}",
            "ok" if db_ok else "err",
        ))
        rows.append((
            "automation.catalog",
            "INDEXED",
            f"registered={reg_count} | discovered_shortcuts={disc_count}",
            "ok",
        ))

        self.subsystem_table.setRowCount(len(rows))
        tone_colors = {
            "ok": QColor("#34D399"),
            "warn": QColor("#FBBF24"),
            "err": QColor("#F87171"),
        }
        for row_idx, (subsys, state, detail, tone) in enumerate(rows):
            self.subsystem_table.setItem(row_idx, 0, QTableWidgetItem(subsys))
            state_item = QTableWidgetItem(state)
            state_item.setForeground(tone_colors[tone])
            self.subsystem_table.setItem(row_idx, 1, state_item)
            self.subsystem_table.setItem(row_idx, 2, QTableWidgetItem(detail))

        self._populate_services_table()
        self.reload_logs()

    def _populate_services_table(self) -> None:
        if self._last_services is None:
            return
        query = self.service_filter.text().strip().lower()
        items = []
        for name in self._last_services.list_services():
            svc = self._last_services.get(name)
            cls_name = type(svc).__name__
            mod_name = type(svc).__module__
            if query and query not in name.lower() and query not in cls_name.lower():
                continue
            items.append((name, cls_name, mod_name))

        self.services_table.setRowCount(len(items))
        for idx, (name, cls_name, mod_name) in enumerate(items):
            self.services_table.setItem(idx, 0, QTableWidgetItem(name))
            self.services_table.setItem(idx, 1, QTableWidgetItem(cls_name))
            mod_item = QTableWidgetItem(mod_name)
            mod_item.setForeground(QColor("#8BA6D1"))
            self.services_table.setItem(idx, 2, mod_item)

    def reload_logs(self) -> None:
        log_path = get_logs_directory() / "friday.log"
        if not log_path.is_file():
            self.log_console.setPlainText(f"No log file found at {log_path}")
            return

        selected_level = self.log_level_filter.currentText()
        try:
            with log_path.open("r", encoding="utf-8", errors="replace") as handle:
                tail = deque(handle, maxlen=150)
        except OSError as exc:
            self.log_console.setPlainText(f"Unable to read log file: {exc}")
            return

        if selected_level != "ALL":
            marker = f"| {selected_level} |"
            lines = [line.rstrip("\r\n") for line in tail if marker in line]
        else:
            lines = [line.rstrip("\r\n") for line in tail]

        self.log_console.setPlainText("\n".join(lines[-80:]) or f"No {selected_level} log entries in tail.")
        sb = self.log_console.verticalScrollBar()
        sb.setValue(sb.maximum())
