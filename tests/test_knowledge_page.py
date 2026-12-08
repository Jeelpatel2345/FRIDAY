
from datetime import datetime
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QListWidgetItem

from app.ui.pages.knowledge_page import KnowledgePage


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def page(qapp):
    widget = KnowledgePage()
    yield widget
    widget.close()
    widget.deleteLater()


class FakeConversationRepository:
    def __init__(self, conversations=None):
        self.conversations = conversations or {}

    def get_conversation(self, conversation_id):
        return self.conversations.get(conversation_id)


class FakeConversationManager:
    def __init__(
        self,
        conversations=None,
        search_results=None,
        active_id=None,
        delete_result=True,
        active_conversation=None,
    ):
        self.conversations = conversations or []
        self.search_results = search_results or []
        self.active_conversation_id = active_id
        self.delete_result = delete_result
        self.active_conversation = active_conversation
        self.repository = FakeConversationRepository()
        self.list_calls = []
        self.search_calls = []
        self.deleted_ids = []
        self.started = 0

    def list_conversations(self, limit=50):
        self.list_calls.append(limit)
        return self.conversations

    def search_conversations(self, query, limit=50):
        self.search_calls.append((query, limit))
        return self.search_results

    def delete_conversation(self, conversation_id):
        self.deleted_ids.append(conversation_id)
        return self.delete_result

    def get_active_conversation(self):
        return self.active_conversation

    def start_conversation(self):
        self.started += 1


class FakeMemoryRepository:
    def __init__(self, memories=None, search_results=None, delete_result=True):
        self.memories = memories or []
        self.search_results = search_results or []
        self.delete_result = delete_result
        self.saved = []
        self.deleted = []
        self.search_calls = []

    def get_all(self):
        return self.memories

    def search(self, query):
        self.search_calls.append(query)
        return self.search_results

    def save(self, **kwargs):
        self.saved.append(kwargs)

    def delete(self, key):
        self.deleted.append(key)
        return self.delete_result


def make_conversation(
    conversation_id="conv-1",
    title="Test conversation",
    updated_at=None,
    messages=None,
):
    return SimpleNamespace(
        id=conversation_id,
        title=title,
        updated_at=updated_at,
        messages=messages or [],
    )


def make_memory(
    key="preferred_editor",
    content="Prefers VS Code",
    category="preference",
):
    return SimpleNamespace(
        memory_key=key,
        content=content,
        category=category,
    )


def add_conversation_item(page, conversation_id="conv-1"):
    item = QListWidgetItem("Test conversation")
    item.setData(Qt.ItemDataRole.UserRole, conversation_id)
    page.conv_list.addItem(item)
    page.conv_list.setCurrentItem(item)
    return item


def add_memory_item(page, key="preferred_editor"):
    item = QListWidgetItem("Test memory")
    item.setData(Qt.ItemDataRole.UserRole, key)
    page.mem_list.addItem(item)
    page.mem_list.setCurrentItem(item)
    return item


# ---------------------------------------------------------------------
# Initialization and service binding
# ---------------------------------------------------------------------

def test_page_initializes_without_services(page):
    assert page._conversation_manager is None
    assert page._memory_repository is None
    assert page.conv_list.count() == 0
    assert page.mem_list.count() == 0


def test_bind_services_stores_services_and_refreshes(page):
    manager = FakeConversationManager(
        conversations=[make_conversation()]
    )
    memory = FakeMemoryRepository(
        memories=[make_memory()]
    )

    page.bind_services(
        conversation_manager=manager,
        memory_repository=memory,
    )

    assert page._conversation_manager is manager
    assert page._memory_repository is memory
    assert page.conv_list.count() == 1
    assert page.mem_list.count() == 1


def test_refresh_loads_both_sections(page):
    manager = FakeConversationManager(
        conversations=[make_conversation()]
    )
    memory = FakeMemoryRepository(
        memories=[make_memory()]
    )
    page.bind_services(
        conversation_manager=manager,
        memory_repository=memory,
    )

    page.refresh()

    assert manager.list_calls
    assert page.conv_list.count() == 1
    assert page.mem_list.count() == 1


# ---------------------------------------------------------------------
# Conversation loading
# ---------------------------------------------------------------------

def test_load_conversations_without_manager_clears_list_and_preview(page):
    page.conv_list.addItem("Old item")
    page.conv_preview.setText("Old preview")

    page._load_conversations()

    assert page.conv_list.count() == 0
    assert page.conv_preview.toPlainText() == ""


def test_load_conversations_uses_list_when_search_is_empty(page):
    manager = FakeConversationManager(
        conversations=[
            make_conversation(
                conversation_id="conv-1",
                title="First",
                updated_at=datetime(2026, 12, 8, 10, 30),
            ),
            make_conversation(
                conversation_id="conv-2",
                title="Second",
            ),
        ],
        active_id="conv-1",
    )
    page.bind_services(
        conversation_manager=manager,
        memory_repository=FakeMemoryRepository(),
    )

    assert manager.list_calls
    assert page.conv_list.count() == 2
    assert "● First" in page.conv_list.item(0).text()
    assert "2026-12-08 10:30" in page.conv_list.item(0).text()
    assert page.conv_list.item(0).data(Qt.ItemDataRole.UserRole) == "conv-1"
    assert page.conv_list.item(1).text().startswith("Second")


def test_load_conversations_searches_when_query_exists(page):
    manager = FakeConversationManager(
        search_results=[make_conversation(title="Search result")]
    )
    page._conversation_manager = manager
    page.conv_search.setText("  Python  ")

    # setText() already triggers the textChanged signal.
    manager.search_calls.clear()

    page._load_conversations()

    assert manager.search_calls == [("Python", 50)]
    assert page.conv_list.count() == 1
    assert "Search result" in page.conv_list.item(0).text()

def test_load_conversations_handles_service_exception(page):
    class BrokenManager:
        active_conversation_id = None

        def list_conversations(self, limit=50):
            raise RuntimeError("Database unavailable")

    page._conversation_manager = BrokenManager()

    page._load_conversations()

    assert page.conv_list.count() == 0


def test_load_conversations_handles_search_exception(page):
    class BrokenManager:
        active_conversation_id = None

        def search_conversations(self, query, limit=50):
            raise RuntimeError("Search unavailable")

    page._conversation_manager = BrokenManager()
    page.conv_search.setText("Python")

    page._load_conversations()

    assert page.conv_list.count() == 0


# ---------------------------------------------------------------------
# Conversation selection and preview
# ---------------------------------------------------------------------

def test_conversation_selection_with_no_current_item(page):
    page.conv_preview.setText("Previous content")

    page._on_conversation_selected(None, None)

    assert page.conv_preview.toPlainText() == ""


def test_conversation_selection_without_manager(page):
    item = QListWidgetItem("Conversation")
    item.setData(Qt.ItemDataRole.UserRole, "conv-1")

    page._on_conversation_selected(item, None)

    assert page.conv_preview.toPlainText() == ""


def test_conversation_selection_without_id(page):
    manager = FakeConversationManager()
    page._conversation_manager = manager
    item = QListWidgetItem("Conversation")

    page._on_conversation_selected(item, None)

    assert page.conv_preview.toPlainText() == ""


def test_conversation_selection_when_conversation_not_found(page):
    manager = FakeConversationManager()
    page._conversation_manager = manager
    item = QListWidgetItem("Conversation")
    item.setData(Qt.ItemDataRole.UserRole, "missing")

    page._on_conversation_selected(item, None)

    assert page.conv_preview.toPlainText() == ""


def test_conversation_selection_displays_user_and_assistant_messages(page):
    conversation = make_conversation(
        messages=[
            SimpleNamespace(role="user", content="Hello FRIDAY"),
            SimpleNamespace(role="assistant", content="Hello!"),
        ]
    )
    manager = FakeConversationManager()
    manager.repository.conversations["conv-1"] = conversation
    page._conversation_manager = manager

    item = QListWidgetItem("Conversation")
    item.setData(Qt.ItemDataRole.UserRole, "conv-1")

    page._on_conversation_selected(item, None)

    html = page.conv_preview.toHtml()
    assert "You:" in html
    assert "FRIDAY:" in html
    assert "Hello FRIDAY" in html
    assert "Hello!" in html


def test_conversation_selection_displays_empty_message(page):
    conversation = make_conversation(messages=[])
    manager = FakeConversationManager()
    manager.repository.conversations["conv-1"] = conversation
    page._conversation_manager = manager

    item = QListWidgetItem("Conversation")
    item.setData(Qt.ItemDataRole.UserRole, "conv-1")

    page._on_conversation_selected(item, None)

    assert "Empty conversation." in page.conv_preview.toHtml()


# ---------------------------------------------------------------------
# Conversation activation
# ---------------------------------------------------------------------

def test_activate_conversation_without_selected_item(page):
    emitted = []
    page.conversation_activated.connect(emitted.append)

    page._activate_selected_conversation()

    assert emitted == []


def test_activate_conversation_with_selected_id(page):
    emitted = []
    page.conversation_activated.connect(emitted.append)

    add_conversation_item(page, "conv-123")
    page._activate_selected_conversation()

    assert emitted == ["conv-123"]


def test_activate_conversation_without_id(page):
    emitted = []
    page.conversation_activated.connect(emitted.append)

    item = QListWidgetItem("Conversation")
    page.conv_list.addItem(item)
    page.conv_list.setCurrentItem(item)

    page._activate_selected_conversation()

    assert emitted == []


# ---------------------------------------------------------------------
# Conversation deletion
# ---------------------------------------------------------------------

def test_delete_conversation_without_selected_item(page):
    page._delete_selected_conversation()


def test_delete_conversation_without_manager(page):
    add_conversation_item(page)
    page._delete_selected_conversation()


def test_delete_conversation_without_id(page):
    page._conversation_manager = FakeConversationManager()
    item = QListWidgetItem("Conversation")
    page.conv_list.addItem(item)
    page.conv_list.setCurrentItem(item)

    page._delete_selected_conversation()

    assert page._conversation_manager.deleted_ids == []


def test_delete_conversation_when_repository_rejects_deletion(page):
    manager = FakeConversationManager(delete_result=False)
    page._conversation_manager = manager
    add_conversation_item(page, "conv-1")

    messages = []
    page.status_message.connect(messages.append)

    page._delete_selected_conversation()

    assert manager.deleted_ids == ["conv-1"]
    assert messages == []


def test_delete_conversation_starts_new_when_no_active_conversation(page):
    manager = FakeConversationManager(
        delete_result=True,
        active_conversation=None,
    )
    page._conversation_manager = manager
    add_conversation_item(page, "conv-1")

    messages = []
    page.status_message.connect(messages.append)

    page._delete_selected_conversation()

    assert manager.deleted_ids == ["conv-1"]
    assert manager.started == 1
    assert messages == ["Conversation deleted."]


def test_delete_conversation_does_not_start_when_active_exists(page):
    active = object()
    manager = FakeConversationManager(
        conversations=[],
        delete_result=True,
        active_conversation=active,
    )
    page._conversation_manager = manager
    add_conversation_item(page, "conv-1")

    messages = []
    page.status_message.connect(messages.append)

    page._delete_selected_conversation()

    assert manager.started == 0
    assert messages == ["Conversation deleted."]


# ---------------------------------------------------------------------
# Memory loading and filtering
# ---------------------------------------------------------------------

def test_load_memories_without_repository(page):
    page.mem_list.addItem("Old memory")

    page._load_memories()

    assert page.mem_list.count() == 0


def test_load_memories_uses_get_all_when_filter_empty(page):
    memory = make_memory()
    repository = FakeMemoryRepository(memories=[memory])
    page._memory_repository = repository

    page._load_memories()

    assert page.mem_list.count() == 1
    assert page.mem_list.item(0).text() == (
        "[preference] preferred_editor: Prefers VS Code"
    )
    assert page.mem_list.item(0).data(
        Qt.ItemDataRole.UserRole
    ) == "preferred_editor"


def test_load_memories_uses_search_when_filter_exists(page):
    repository = FakeMemoryRepository(
        search_results=[make_memory(key="python_editor")]
    )
    page._memory_repository = repository
    page.mem_search.setText("  editor  ")

    # setText() already triggers the textChanged signal.
    repository.search_calls.clear()

    page._load_memories()

    assert repository.search_calls == ["editor"]
    assert page.mem_list.count() == 1
    assert "python_editor" in page.mem_list.item(0).text()

def test_load_memories_handles_repository_exception(page):
    class BrokenRepository:
        def get_all(self):
            raise RuntimeError("Database unavailable")

    page._memory_repository = BrokenRepository()

    page._load_memories()

    assert page.mem_list.count() == 0


def test_load_memories_handles_search_exception(page):
    class BrokenRepository:
        def search(self, query):
            raise RuntimeError("Search unavailable")

    page._memory_repository = BrokenRepository()
    page.mem_search.setText("editor")

    page._load_memories()

    assert page.mem_list.count() == 0


# ---------------------------------------------------------------------
# Memory saving
# ---------------------------------------------------------------------

def test_save_memory_without_repository(page):
    page._save_memory()


def test_save_memory_rejects_empty_key(page):
    repository = FakeMemoryRepository()
    page._memory_repository = repository
    page.mem_key_input.setText("")
    page.mem_content_input.setText("Some content")

    messages = []
    page.status_message.connect(messages.append)

    page._save_memory()

    assert repository.saved == []
    assert messages == ["Enter both memory key and content."]


def test_save_memory_rejects_empty_content(page):
    repository = FakeMemoryRepository()
    page._memory_repository = repository
    page.mem_key_input.setText("editor")
    page.mem_content_input.setText("  ")

    messages = []
    page.status_message.connect(messages.append)

    page._save_memory()

    assert repository.saved == []
    assert messages == ["Enter both memory key and content."]


def test_save_memory_uses_default_category(page):
    repository = FakeMemoryRepository()
    page._memory_repository = repository

    page.mem_key_input.setText("preferred_editor")
    page.mem_content_input.setText("VS Code")
    page.mem_cat_input.setText("  ")

    messages = []
    page.status_message.connect(messages.append)

    page._save_memory()

    assert repository.saved == [
        {
            "memory_key": "preferred_editor",
            "content": "VS Code",
            "category": "general",
        }
    ]
    assert page.mem_key_input.text() == ""
    assert page.mem_cat_input.text() == ""
    assert page.mem_content_input.text() == ""
    assert messages == ["Saved memory 'preferred_editor'."]


def test_save_memory_uses_custom_category(page):
    repository = FakeMemoryRepository()
    page._memory_repository = repository

    page.mem_key_input.setText("preferred_editor")
    page.mem_content_input.setText("VS Code")
    page.mem_cat_input.setText("preference")

    page._save_memory()

    assert repository.saved[0]["category"] == "preference"


def test_save_memory_trims_input_values(page):
    repository = FakeMemoryRepository()
    page._memory_repository = repository

    page.mem_key_input.setText("  editor  ")
    page.mem_content_input.setText("  VS Code  ")
    page.mem_cat_input.setText("  tools  ")

    page._save_memory()

    assert repository.saved == [
        {
            "memory_key": "editor",
            "content": "VS Code",
            "category": "tools",
        }
    ]


# ---------------------------------------------------------------------
# Memory deletion
# ---------------------------------------------------------------------

def test_delete_memory_without_selected_item(page):
    page._delete_selected_memory()


def test_delete_memory_without_repository(page):
    add_memory_item(page)
    page._delete_selected_memory()


def test_delete_memory_without_key(page):
    page._memory_repository = FakeMemoryRepository()
    item = QListWidgetItem("Memory")
    page.mem_list.addItem(item)
    page.mem_list.setCurrentItem(item)

    page._delete_selected_memory()

    assert page._memory_repository.deleted == []


def test_delete_memory_when_repository_rejects_deletion(page):
    repository = FakeMemoryRepository(delete_result=False)
    page._memory_repository = repository
    add_memory_item(page, "editor")

    messages = []
    page.status_message.connect(messages.append)

    page._delete_selected_memory()

    assert repository.deleted == ["editor"]
    assert messages == []


def test_delete_memory_success(page):
    repository = FakeMemoryRepository(
        memories=[make_memory()]
    )
    page._memory_repository = repository
    add_memory_item(page, "preferred_editor")

    messages = []
    page.status_message.connect(messages.append)

    page._delete_selected_memory()

    assert repository.deleted == ["preferred_editor"]
    assert messages == ["Deleted memory 'preferred_editor'."]
