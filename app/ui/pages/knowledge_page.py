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
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)


class KnowledgePage(QWidget):
    """Browse conversation history and manage long-term user memories."""

    conversation_activated = Signal(str)
    status_message = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._conversation_manager: Any = None
        self._memory_repository: Any = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        heading = QLabel("Knowledge & Memory")
        heading.setObjectName("pageHeading")
        subtitle = QLabel(
            "Inspect saved conversations and manage long-term user memory stored in FRIDAY's database."
        )
        subtitle.setObjectName("pageSubtitle")
        title_box.addWidget(heading)
        title_box.addWidget(subtitle)

        self.refresh_button = QPushButton("↻  Refresh")
        self.refresh_button.setObjectName("primary")
        self.refresh_button.clicked.connect(self.refresh)

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.refresh_button)
        root.addLayout(header)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(8)

        # LEFT: Conversation History
        conv_panel = QFrame()
        conv_panel.setObjectName("glassPanel")
        conv_layout = QVBoxLayout(conv_panel)
        conv_layout.setContentsMargins(16, 14, 16, 14)
        conv_layout.setSpacing(10)

        conv_title = QLabel("CONVERSATION HISTORY")
        conv_title.setObjectName("sectionTitle")
        conv_layout.addWidget(conv_title)

        search_row = QHBoxLayout()
        self.conv_search = QLineEdit()
        self.conv_search.setPlaceholderText("Search conversations...")
        self.conv_search.textChanged.connect(self._load_conversations)
        search_row.addWidget(self.conv_search)
        conv_layout.addLayout(search_row)

        self.conv_list = QListWidget()
        self.conv_list.currentItemChanged.connect(self._on_conversation_selected)
        conv_layout.addWidget(self.conv_list, 2)

        self.conv_preview = QTextBrowser()
        self.conv_preview.setMinimumHeight(140)
        conv_layout.addWidget(self.conv_preview, 2)

        conv_actions = QHBoxLayout()
        self.activate_conv_btn = QPushButton("Open in Assistant")
        self.activate_conv_btn.setObjectName("primary")
        self.activate_conv_btn.clicked.connect(self._activate_selected_conversation)

        self.delete_conv_btn = QPushButton("Delete")
        self.delete_conv_btn.setObjectName("danger")
        self.delete_conv_btn.clicked.connect(self._delete_selected_conversation)

        conv_actions.addWidget(self.activate_conv_btn)
        conv_actions.addWidget(self.delete_conv_btn)
        conv_layout.addLayout(conv_actions)

        # RIGHT: Long-term User Memory
        mem_panel = QFrame()
        mem_panel.setObjectName("glassPanel")
        mem_layout = QVBoxLayout(mem_panel)
        mem_layout.setContentsMargins(16, 14, 16, 14)
        mem_layout.setSpacing(10)

        mem_title = QLabel("LONG-TERM USER MEMORY")
        mem_title.setObjectName("sectionTitle")
        mem_layout.addWidget(mem_title)

        self.mem_search = QLineEdit()
        self.mem_search.setPlaceholderText("Filter saved memories...")
        self.mem_search.textChanged.connect(self._load_memories)
        mem_layout.addWidget(self.mem_search)

        self.mem_list = QListWidget()
        mem_layout.addWidget(self.mem_list, 1)

        add_title = QLabel("ADD MEMORY")
        add_title.setObjectName("sectionTitle")
        mem_layout.addWidget(add_title)

        form_row1 = QHBoxLayout()
        self.mem_key_input = QLineEdit()
        self.mem_key_input.setPlaceholderText("Key (e.g. preferred_editor)")
        self.mem_cat_input = QLineEdit()
        self.mem_cat_input.setPlaceholderText("Category (e.g. preference)")
        form_row1.addWidget(self.mem_key_input, 2)
        form_row1.addWidget(self.mem_cat_input, 1)
        mem_layout.addLayout(form_row1)

        form_row2 = QHBoxLayout()
        self.mem_content_input = QLineEdit()
        self.mem_content_input.setPlaceholderText("Memory detail (e.g. Prefers VS Code for Python)")
        self.save_mem_btn = QPushButton("Save Memory")
        self.save_mem_btn.setObjectName("primary")
        self.save_mem_btn.clicked.connect(self._save_memory)
        self.delete_mem_btn = QPushButton("Delete Selected")
        self.delete_mem_btn.setObjectName("danger")
        self.delete_mem_btn.clicked.connect(self._delete_selected_memory)
        form_row2.addWidget(self.mem_content_input, 1)
        form_row2.addWidget(self.save_mem_btn)
        form_row2.addWidget(self.delete_mem_btn)
        mem_layout.addLayout(form_row2)

        splitter.addWidget(conv_panel)
        splitter.addWidget(mem_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

    def bind_services(self, *, conversation_manager: Any, memory_repository: Any) -> None:
        self._conversation_manager = conversation_manager
        self._memory_repository = memory_repository
        self.refresh()

    def refresh(self) -> None:
        self._load_conversations()
        self._load_memories()

    def _load_conversations(self) -> None:
        self.conv_list.clear()
        self.conv_preview.clear()
        if self._conversation_manager is None:
            return

        query = self.conv_search.text().strip()
        try:
            conversations = (
                self._conversation_manager.search_conversations(query, limit=50)
                if query
                else self._conversation_manager.list_conversations(limit=50)
            )
        except Exception:
            conversations = []

        active_id = getattr(self._conversation_manager, "active_conversation_id", None)
        for conv in conversations:
            marker = "● " if conv.id == active_id else ""
            updated = conv.updated_at.strftime("%Y-%m-%d %H:%M") if conv.updated_at else ""
            item = QListWidgetItem(f"{marker}{conv.title}  ({updated})")
            item.setData(Qt.ItemDataRole.UserRole, conv.id)
            self.conv_list.addItem(item)

    def _on_conversation_selected(self, current: QListWidgetItem | None, _prev) -> None:
        self.conv_preview.clear()
        if current is None or self._conversation_manager is None:
            return
        conv_id = current.data(Qt.ItemDataRole.UserRole)
        if not conv_id:
            return

        conv = self._conversation_manager.repository.get_conversation(conv_id)
        if conv is None:
            return

        lines = []
        for msg in conv.messages:
            role = "You" if msg.role == "user" else "FRIDAY"
            lines.append(f"<p><b style='color:#7DD3FC;'>{role}:</b> {msg.content}</p>")
        self.conv_preview.setHtml("".join(lines) or "<i>Empty conversation.</i>")

    def _activate_selected_conversation(self) -> None:
        item = self.conv_list.currentItem()
        if item is None:
            return
        conv_id = item.data(Qt.ItemDataRole.UserRole)
        if conv_id:
            self.conversation_activated.emit(conv_id)

    def _delete_selected_conversation(self) -> None:
        item = self.conv_list.currentItem()
        if item is None or self._conversation_manager is None:
            return
        conv_id = item.data(Qt.ItemDataRole.UserRole)
        if not conv_id:
            return
        if self._conversation_manager.delete_conversation(conv_id):
            if self._conversation_manager.get_active_conversation() is None:
                self._conversation_manager.start_conversation()
            self.refresh()
            self.status_message.emit("Conversation deleted.")

    def _load_memories(self) -> None:
        self.mem_list.clear()
        if self._memory_repository is None:
            return
        query = self.mem_search.text().strip()
        try:
            memories = (
                self._memory_repository.search(query)
                if query
                else self._memory_repository.get_all()
            )
        except Exception:
            memories = []

        for mem in memories:
            item = QListWidgetItem(f"[{mem.category}] {mem.memory_key}: {mem.content}")
            item.setData(Qt.ItemDataRole.UserRole, mem.memory_key)
            self.mem_list.addItem(item)

    def _save_memory(self) -> None:
        if self._memory_repository is None:
            return
        key = self.mem_key_input.text().strip()
        content = self.mem_content_input.text().strip()
        category = self.mem_cat_input.text().strip() or "general"
        if not key or not content:
            self.status_message.emit("Enter both memory key and content.")
            return
        self._memory_repository.save(memory_key=key, content=content, category=category)
        self.mem_key_input.clear()
        self.mem_cat_input.clear()
        self.mem_content_input.clear()
        self._load_memories()
        self.status_message.emit(f"Saved memory '{key}'.")

    def _delete_selected_memory(self) -> None:
        item = self.mem_list.currentItem()
        if item is None or self._memory_repository is None:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        if key and self._memory_repository.delete(key):
            self._load_memories()
            self.status_message.emit(f"Deleted memory '{key}'.")
