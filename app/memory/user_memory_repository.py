
from sqlalchemy import select

from app.memory.database import Database
from app.memory.models import UserMemory


class UserMemoryRepository:
    """Manage user-approved and automatically learned long-term memories."""

    ALLOWED_SOURCES = {"user", "automatic"}

    def __init__(self, database: Database) -> None:
        self.database = database

    def save(
        self,
        memory_key: str,
        content: str,
        category: str = "general",
        *,
        source: str = "user",
    ) -> UserMemory:
        if not isinstance(memory_key, str) or not memory_key.strip():
            raise ValueError("Memory key cannot be empty.")

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Memory content cannot be empty.")

        if not isinstance(category, str) or not category.strip():
            raise ValueError("Memory category cannot be empty.")

        if not isinstance(source, str) or source.strip().lower() not in self.ALLOWED_SOURCES:
            raise ValueError("Memory source must be 'user' or 'automatic'.")

        memory_key = memory_key.strip()
        content = content.strip()
        category = category.strip().lower()
        source = source.strip().lower()

        with self.database.session() as session:
            memory = session.scalar(
                select(UserMemory).where(
                    UserMemory.memory_key == memory_key
                )
            )

            if memory is None:
                memory = UserMemory(
                    memory_key=memory_key,
                    content=content,
                    category=category,
                    source=source,
                )
                session.add(memory)

            elif memory.source == "user" and source == "automatic":
                # Automatic learning must not overwrite user-approved memory.
                pass

            else:
                memory.content = content
                memory.category = category
                memory.source = source

            session.flush()
            session.refresh(memory)

        return memory

    def get(self, memory_key: str) -> UserMemory | None:
        with self.database.session() as session:
            return session.scalar(
                select(UserMemory).where(
                    UserMemory.memory_key == memory_key
                )
            )

    def get_all(self) -> list[UserMemory]:
        with self.database.session() as session:
            statement = select(UserMemory).order_by(
                UserMemory.created_at.asc()
            )
            return list(session.scalars(statement).all())

    def search(self, query: str) -> list[UserMemory]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query cannot be empty.")

        escaped = (
            query.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        pattern = f"%{escaped}%"

        statement = select(UserMemory).where(
            UserMemory.content.ilike(pattern, escape="\\")
            | UserMemory.memory_key.ilike(pattern, escape="\\")
        )

        with self.database.session() as session:
            return list(session.scalars(statement).all())

    def delete(self, memory_key: str) -> bool:
        with self.database.session() as session:
            memory = session.scalar(
                select(UserMemory).where(
                    UserMemory.memory_key == memory_key
                )
            )

            if memory is None:
                return False

            session.delete(memory)
            return True

    def clear_all(self) -> int:
        with self.database.session() as session:
            memories = list(
                session.scalars(select(UserMemory)).all()
            )

            count = len(memories)

            for memory in memories:
                session.delete(memory)

            return count
