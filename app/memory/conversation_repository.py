
import re

from sqlalchemy import desc, select
from sqlalchemy.orm import selectinload

from app.memory.database import Database
from app.memory.models import (
    Conversation,
    Message,
    utc_now,
)


class ConversationRepository:
    """Manage FRIDAY conversations and their messages."""

    ALLOWED_ROLES = {"user", "assistant", "system"}
    DEFAULT_TITLE = "New Conversation"
    MAX_AUTO_TITLE_LENGTH = 60

    def __init__(self, database: Database) -> None:
        self.database = database


    @staticmethod
    def _build_title_from_message(content: str) -> str:
        """Create a clean, readable title from the first user message."""

        if not isinstance(content, str):
            raise TypeError("Message content must be a string.")

        normalized = " ".join(content.split())

        if not normalized:
            return ConversationRepository.DEFAULT_TITLE

        sentences = re.split(
            r"(?<=[.!?])\s+",
            normalized,
            maxsplit=1,
        )

        title = sentences[0].strip()

        if len(sentences) > 1:
            # Remove punctuation ending the first sentence.
            title = title.rstrip(" \t\r\n-—:;,.!?")
        else:
            # Remove periods and exclamation marks, but preserve
            # a single question mark at the end.
            title = title.rstrip(" \t\r\n-—:;,.!")
            
            if title.endswith("?"):
                title = title.rstrip("?") + "?"

        # Remove unwanted leading punctuation.
        title = title.lstrip(" \t\r\n-—:;,.")

        max_length = ConversationRepository.MAX_AUTO_TITLE_LENGTH

        if len(title) > max_length:
            shortened = title[:max_length - 3].rsplit(" ", 1)[0]

            if not shortened:
                shortened = title[:max_length - 3]

            title = shortened.rstrip(" ,;:-") + "..."

        if title:
            title = title[0].upper() + title[1:]

        return title or ConversationRepository.DEFAULT_TITLE

    def create_conversation(
        self,
        title: str = "New Conversation",
    ) -> Conversation:
        """Create and return a new conversation."""

        if not isinstance(title, str) or not title.strip():
            raise ValueError("Conversation title cannot be empty.")

        conversation = Conversation(
            title=title.strip()[:200],
        )

        with self.database.session() as session:
            session.add(conversation)
            session.flush()

        return conversation

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
    ) -> Message:
        """Save a message and update its conversation."""

        if (
            not isinstance(conversation_id, str)
            or not conversation_id.strip()
        ):
            raise ValueError("Conversation ID is required.")

        if role not in self.ALLOWED_ROLES:
            raise ValueError(f"Invalid message role: {role}")

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Message content cannot be empty.")

        clean_content = content.strip()

        with self.database.session() as session:
            conversation = session.get(
                Conversation,
                conversation_id,
            )

            if conversation is None:
                raise LookupError("Conversation not found.")

            message = Message(
                conversation_id=conversation_id,
                role=role,
                content=clean_content,
            )

            session.add(message)

            conversation.updated_at = utc_now()

            # Automatically name a conversation from its first user message.
            if (
                role == "user"
                and conversation.title == self.DEFAULT_TITLE
            ):
                conversation.title = self._build_title_from_message(
                    clean_content
                )

            session.flush()

        return message

    def get_conversation(
        self,
        conversation_id: str,
    ) -> Conversation | None:
        """Retrieve a conversation with all its messages."""

        with self.database.session() as session:
            statement = (
                select(Conversation)
                .options(selectinload(Conversation.messages))
                .where(Conversation.id == conversation_id)
            )

            return session.scalars(statement).first()

    def get_messages(
        self,
        conversation_id: str,
    ) -> list[Message]:
        """Retrieve messages in chronological order."""

        with self.database.session() as session:
            statement = (
                select(Message)
                .where(
                    Message.conversation_id == conversation_id
                )
                .order_by(Message.id.asc())
            )

            return list(session.scalars(statement).all())

    def list_conversations(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Conversation]:
        """List conversations, newest activity first."""

        if limit < 1 or offset < 0:
            raise ValueError(
                "Limit must be positive and offset cannot be negative."
            )

        with self.database.session() as session:
            statement = (
                select(Conversation)
                .order_by(desc(Conversation.updated_at))
                .offset(offset)
                .limit(limit)
            )

            return list(session.scalars(statement).all())

    def rename_conversation(
        self,
        conversation_id: str,
        new_title: str,
    ) -> Conversation | None:
        """Rename an existing conversation."""

        if not isinstance(new_title, str) or not new_title.strip():
            raise ValueError("Conversation title cannot be empty.")

        with self.database.session() as session:
            conversation = session.get(
                Conversation,
                conversation_id,
            )

            if conversation is None:
                return None

            conversation.title = new_title.strip()[:200]
            conversation.updated_at = utc_now()

            session.flush()

        return conversation

    def search_conversations(
        self,
        query: str,
        limit: int = 50,
    ) -> list[Conversation]:
        """Search conversation titles and their messages."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if limit < 1:
            raise ValueError("Search limit must be positive.")

        escaped = (
            query.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        search_pattern = f"%{escaped}%"

        with self.database.session() as session:
            statement = (
                select(Conversation)
                .where(
                    Conversation.title.ilike(search_pattern, escape="\\")
                    | Conversation.messages.any(
                        Message.content.ilike(search_pattern, escape="\\")
                    )
                )
                .order_by(desc(Conversation.updated_at))
                .limit(limit)
            )

            return list(session.scalars(statement).all())

    def search_messages(
        self,
        query: str,
        limit: int = 100,
    ) -> list[Message]:
        """Search message contents across all conversations."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if limit < 1:
            raise ValueError("Search limit must be positive.")

        escaped = (
            query.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        search_pattern = f"%{escaped}%"

        with self.database.session() as session:
            statement = (
                select(Message)
                .where(Message.content.ilike(search_pattern, escape="\\"))
                .order_by(desc(Message.created_at))
                .limit(limit)
            )

            return list(session.scalars(statement).all())

    def delete_conversation(
        self,
        conversation_id: str,
    ) -> bool:
        """Delete a conversation and its associated messages."""

        with self.database.session() as session:
            conversation = session.get(
                Conversation,
                conversation_id,
            )

            if conversation is None:
                return False

            session.delete(conversation)

        return True
