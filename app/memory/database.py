
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import DatabaseError
from app.core.paths import resolve_project_path
from app.memory.models import Base
from app.utils.logger import logger


class Database:
    """FRIDAY database manager with cross-platform path support."""

    def __init__(self, database_url: str | None = None):

        if database_url is None:
            database_url = "sqlite:///data/friday.db"

        parsed_url = make_url(database_url)

        # Resolve SQLite paths independently of the working directory.
        if parsed_url.get_backend_name() == "sqlite":

            database_path = parsed_url.database

            # Preserve in-memory SQLite databases.
            if database_path and database_path != ":memory:":

                path = resolve_project_path(database_path)

                path.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                parsed_url = parsed_url.set(
                    database=path.as_posix()
                )

        connect_args = {}

        if parsed_url.get_backend_name() == "sqlite":
            connect_args["check_same_thread"] = False

        self.engine: Engine = create_engine(
            parsed_url,
            connect_args=connect_args,
            pool_pre_ping=True
        )

        self.SessionLocal = sessionmaker(
            bind=self.engine,
            expire_on_commit=False
        )

        self._initialized = False

    def backup(self, destination: str) -> Path:
        """Create a consistent SQLite database backup."""

        if not self._initialized:
            raise DatabaseError(
                "Cannot back up an uninitialized database."
            )

        if self.engine.url.get_backend_name() != "sqlite":
            raise DatabaseError(
                "This backup method currently supports SQLite only."
            )

        source_path = self.engine.url.database

        if not source_path or source_path == ":memory:":
            raise DatabaseError(
                "A file-backed SQLite database is required."
            )

        if not isinstance(destination, str) or not destination.strip():
            raise DatabaseError(
                "A valid backup destination path is required."
            )

        backup_path = Path(destination.strip()).expanduser().resolve()

        if backup_path == Path(source_path).resolve():
            raise DatabaseError(
                "Backup destination cannot be the source database."
            )

        backup_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        raw_connection = self.engine.raw_connection()

        try:
            source_connection = raw_connection.driver_connection

            with sqlite3.connect(str(backup_path)) as target_connection:
                source_connection.backup(target_connection)

            logger.info(
                "Database backup created: %s",
                backup_path
            )

            return backup_path

        except Exception as error:
            logger.exception("Database backup failed.")

            raise DatabaseError(
                "Unable to create database backup."
            ) from error

        finally:
            raw_connection.close()

    def initialize(self) -> None:
        """Initialize database tables and verify connectivity."""

        if self._initialized:
            return

        try:
            Base.metadata.create_all(self.engine)

            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))

            self._initialized = True

            logger.info(
                "FRIDAY database initialized successfully."
            )

        except Exception:
            logger.exception("Database initialization failed.")
            raise

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Provide a transactional database session."""

        if not self._initialized:
            raise RuntimeError(
                "Database is not initialized."
            )

        db_session = self.SessionLocal()

        try:
            yield db_session
            db_session.commit()

        except Exception:
            db_session.rollback()
            raise

        finally:
            db_session.close()

    def health_check(self) -> bool:
        """Check whether the database is accessible."""

        if not self._initialized:
            return False

        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))

            return True

        except Exception:
            logger.exception(
                "Database health check failed."
            )

            return False

    def close(self) -> None:
        """Close database connections and reset initialization."""

        self.engine.dispose()
        self._initialized = False

        logger.info(
            "Database connection pool closed."
        )
