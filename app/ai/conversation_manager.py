
from app.memory.conversation_repository import ConversationRepository
from app.memory.models import Conversation, Message
from app.memory.settings_store import SettingsStore


class ConversationManager:
    """Manage FRIDAY conversations and control AI context size."""

    ACTIVE_CONVERSATION_KEY = "active_conversation_id"

    def __init__(
        self,
        repository: ConversationRepository,
        max_context_messages: int = 20,
        max_context_characters: int = 12000,
        settings_store: SettingsStore | None = None,
    ) -> None:
        if max_context_messages < 1:
            raise ValueError("Context message limit must be at least 1.")

        if max_context_characters < 1:
            raise ValueError("Context character limit must be at least 1.")

        self.repository = repository
        self.settings_store = settings_store
        self.max_context_messages = max_context_messages
        self.max_context_characters = max_context_characters
        self.active_conversation_id: str | None = None

    def _save_active_conversation_id(self) -> None:
        if self.settings_store is None:
            return

        if self.active_conversation_id is None:
            self.settings_store.delete(self.ACTIVE_CONVERSATION_KEY)
        else:
            self.settings_store.set(
                self.ACTIVE_CONVERSATION_KEY,
                self.active_conversation_id,
            )

    def restore_active_conversation(self) -> bool:
        """Restore the last active conversation. Return True if restored."""
        if self.settings_store is None:
            return False

        saved_id = self.settings_store.get(
            self.ACTIVE_CONVERSATION_KEY
        )

        if not isinstance(saved_id, str) or not saved_id.strip():
            self.active_conversation_id = None
            self.settings_store.delete(self.ACTIVE_CONVERSATION_KEY)
            return False

        conversation = self.repository.get_conversation(saved_id)

        if conversation is None:
            self.active_conversation_id = None
            self.settings_store.delete(self.ACTIVE_CONVERSATION_KEY)
            return False

        self.active_conversation_id = conversation.id
        return True

    def start_conversation(
        self,
        title: str = "New Conversation",
    ) -> Conversation:
        conversation = self.repository.create_conversation(title)
        self.active_conversation_id = conversation.id
        self._save_active_conversation_id()
        return conversation

    def switch_conversation(
        self,
        conversation_id: str,
    ) -> Conversation:
        conversation = self.repository.get_conversation(conversation_id)

        if conversation is None:
            raise LookupError("Conversation not found.")

        self.active_conversation_id = conversation.id
        self._save_active_conversation_id()
        return conversation

    def get_active_conversation(self) -> Conversation | None:
        if self.active_conversation_id is None:
            return None

        return self.repository.get_conversation(
            self.active_conversation_id
        )

    def add_user_message(self, content: str) -> Message:
        conversation_id = self._require_active_conversation()
        return self.repository.add_message(
            conversation_id,
            "user",
            content,
        )

    def add_assistant_message(self, content: str) -> Message:
        conversation_id = self._require_active_conversation()
        return self.repository.add_message(
            conversation_id,
            "assistant",
            content,
        )

    def get_history(self) -> list[Message]:
        conversation_id = self._require_active_conversation()
        return self.repository.get_messages(conversation_id)

    def get_context(self) -> list[dict[str, str]]:
        """Return recent messages within both context limits."""
        history = self.get_history()
        recent_messages = history[-self.max_context_messages:]

        selected_messages: list[dict[str, str]] = []
        total_characters = 0

        for message in reversed(recent_messages):
            content = message.content
            remaining = self.max_context_characters - total_characters

            if remaining <= 0:
                break

            if len(content) > remaining:
                if not selected_messages:
                    content = content[-remaining:]
                else:
                    break

            selected_messages.append({
                "role": message.role,
                "content": content,
            })
            total_characters += len(content)

        selected_messages.reverse()
        return selected_messages

    def clear_active_conversation(self) -> bool:
        conversation_id = self._require_active_conversation()
        deleted = self.repository.delete_conversation(conversation_id)

        if deleted:
            self.active_conversation_id = None
            self._save_active_conversation_id()

        return deleted

    def search_conversations(
        self,
        query: str,
        limit: int = 50,
    ) -> list[Conversation]:
        return self.repository.search_conversations(
            query=query,
            limit=limit,
        )

    def search_messages(
        self,
        query: str,
        limit: int = 100,
    ) -> list[Message]:
        return self.repository.search_messages(
            query=query,
            limit=limit,
        )

    def list_conversations(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Conversation]:
        return self.repository.list_conversations(
            limit=limit,
            offset=offset,
        )

    def rename_conversation(
        self,
        conversation_id: str,
        new_title: str,
    ) -> Conversation | None:
        return self.repository.rename_conversation(
            conversation_id,
            new_title,
        )

    def delete_conversation(self, conversation_id: str) -> bool:
        deleted = self.repository.delete_conversation(conversation_id)

        if deleted and self.active_conversation_id == conversation_id:
            self.active_conversation_id = None
            self._save_active_conversation_id()

        return deleted

    def _require_active_conversation(self) -> str:
        if self.active_conversation_id is None:
            raise RuntimeError(
                "No active conversation. Start a conversation first."
            )

        return self.active_conversation_id
