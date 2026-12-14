
import json
from pathlib import Path
from typing import Any

from app.memory.conversation_repository import ConversationRepository


class ConversationTransfer:
    """Export and import FRIDAY conversations as JSON files."""

    FORMAT_VERSION = 1
    MAX_FILE_SIZE = 10 * 1024 * 1024
    MAX_MESSAGES = 10000
    MAX_MESSAGE_LENGTH = 100000
    MAX_TITLE_LENGTH = 200
    ALLOWED_ROLES = {"user", "assistant", "system"}

    def __init__(self, repository: ConversationRepository) -> None:
        self.repository = repository

    def export_conversation(
        self,
        conversation_id: str,
        destination: str | Path,
    ) -> Path:
        conversation = self.repository.get_conversation(conversation_id)

        if conversation is None:
            raise LookupError("Conversation not found.")

        messages = self.repository.get_messages(conversation_id)

        if len(messages) > self.MAX_MESSAGES:
            raise ValueError("Conversation contains too many messages.")

        data = {
            "format_version": self.FORMAT_VERSION,
            "title": conversation.title,
            "messages": [
                {
                    "role": message.role,
                    "content": message.content,
                }
                for message in messages
            ],
        }

        serialized_data = json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
        )

        if len(serialized_data.encode("utf-8")) > self.MAX_FILE_SIZE:
            raise ValueError("Export file exceeds the 10 MB limit.")

        if not isinstance(destination, (str, Path)) or not str(destination).strip():
            raise ValueError("A valid export file path is required.")

        destination_path = Path(str(destination).strip()).expanduser().resolve()

        if destination_path.suffix.lower() != ".json":
            raise ValueError("Conversation exports must use a .json file.")

        destination_path.parent.mkdir(parents=True, exist_ok=True)

        temporary_path = destination_path.with_name(
            destination_path.name + ".tmp"
        )

        try:
            temporary_path.write_text(
                serialized_data,
                encoding="utf-8",
            )
            temporary_path.replace(destination_path)
        except OSError:
            temporary_path.unlink(missing_ok=True)
            raise

        return destination_path

    def import_conversation(
        self,
        source: str | Path,
    ):
        if not isinstance(source, (str, Path)) or not str(source).strip():
            raise ValueError("A valid import file path is required.")

        source_path = Path(str(source).strip()).expanduser().resolve()

        if not source_path.is_file():
            raise FileNotFoundError("Conversation file does not exist.")

        if source_path.suffix.lower() != ".json":
            raise ValueError("Only JSON conversation files are supported.")

        if source_path.stat().st_size > self.MAX_FILE_SIZE:
            raise ValueError("Conversation file exceeds the 10 MB limit.")

        try:
            data = json.loads(source_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError("Invalid conversation JSON file.") from error

        self._validate_data(data)

        conversation = self.repository.create_conversation(data["title"])

        try:
            for message in data["messages"]:
                self.repository.add_message(
                    conversation.id,
                    message["role"],
                    message["content"],
                )
        except Exception:
            self.repository.delete_conversation(conversation.id)
            raise

        imported = self.repository.get_conversation(conversation.id)

        if imported is None:
            raise RuntimeError(
                "Imported conversation could not be retrieved."
            )

        return imported

    def _validate_data(self, data: Any) -> None:
        if not isinstance(data, dict):
            raise ValueError("Invalid conversation format.")

        version = data.get("format_version")

        if (
            isinstance(version, bool)
            or not isinstance(version, int)
            or version != self.FORMAT_VERSION
        ):
            raise ValueError("Unsupported conversation file version.")

        title = data.get("title")

        if (
            not isinstance(title, str)
            or not title.strip()
            or len(title.strip()) > self.MAX_TITLE_LENGTH
        ):
            raise ValueError("Conversation title is invalid.")

        messages = data.get("messages")

        if not isinstance(messages, list):
            raise ValueError("Conversation messages must be a list.")

        if len(messages) > self.MAX_MESSAGES:
            raise ValueError("Conversation contains too many messages.")

        for message in messages:
            if not isinstance(message, dict):
                raise ValueError("Invalid message entry.")

            role = message.get("role")
            content = message.get("content")

            if not isinstance(role, str) or role not in self.ALLOWED_ROLES:
                raise ValueError(f"Invalid message role: {role}")

            if not isinstance(content, str) or not content.strip():
                raise ValueError("Message content cannot be empty.")

            if len(content) > self.MAX_MESSAGE_LENGTH:
                raise ValueError("Message content exceeds maximum allowed length.")
