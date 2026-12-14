
from __future__ import annotations

import platform

from app.ai.manager import initialize_ai_provider
from app.ai.conversation_manager import ConversationManager

from app.core.assistant import FridayAssistant
from app.core.config import settings
from app.core.events import EventBus
from app.core.health import HealthMonitor
from app.core.lifecycle import ApplicationLifecycle
from app.core.preferences import PreferencesManager
from app.core.services import ServiceContainer

from app.memory.conversation_repository import ConversationRepository
from app.memory.conversation_transfer import ConversationTransfer
from app.memory.database import Database
from app.memory.settings_store import SettingsStore
from app.memory.user_memory_repository import UserMemoryRepository

from app.utils.logger import logger

# Automation
from app.automation.application_discovery import (
    WindowsApplicationDiscovery,
)
from app.automation.application_index import ApplicationIndex
from app.automation.application_resolver import ApplicationResolver
from app.automation.catalog_service import ApplicationCatalogService
from app.automation.command_router import NaturalLanguageCommandRouter
from app.automation.default_applications import (
    create_default_application_registry,
)
from app.automation.setup import create_command_executor
from app.automation.website_launcher import WebsiteLauncher

# Voice
from app.voice.assistant_service import VoiceAssistantService
from app.voice.audio_capture import AudioCapture
from app.voice.setup import create_configured_voice_providers
from app.voice.speech_to_text import SpeechToTextService

from app.memory.memory_extractor import MemoryExtractor

class FridayApplication:
    """Main application bootstrap and service composition."""

    def __init__(self) -> None:
        # --------------------------------------------------
        # Core application services
        # --------------------------------------------------
        self.event_bus = EventBus()
        self.services = ServiceContainer()
        self.health_monitor = HealthMonitor()

        # --------------------------------------------------
        # Database and database-backed services
        # --------------------------------------------------
        self.database = Database(settings.DATABASE_URL)

        self.settings_store = SettingsStore(self.database)
        self.preferences_manager = PreferencesManager(
            settings_store=self.settings_store,
            config=settings,
        )

        self.conversation_repository = ConversationRepository(
            self.database
        )

        self.user_memory_repository = UserMemoryRepository(
            self.database
        )

        self.conversation_manager = ConversationManager(
            repository=self.conversation_repository,
            max_context_messages=20,
            max_context_characters=12000,
            settings_store=self.settings_store,
        )

        self.conversation_transfer = ConversationTransfer(
            self.conversation_repository
        )

        # --------------------------------------------------
        # AI provider and main assistant
        # --------------------------------------------------
        self.ai_provider = initialize_ai_provider(settings)
        
        self.memory_extractor = (
            MemoryExtractor(
                ai_provider=self.ai_provider,
                memory_repository=self.user_memory_repository,
            )
            if self.ai_provider is not None
            else None
        )

        # --------------------------------------------------
        # Shared application catalogue and automation
        # --------------------------------------------------
        self.application_registry = (
            create_default_application_registry()
        )

        self.application_discovery = None
        self.application_index = None
        self.application_resolver = None

        # Windows Start Menu discovery is currently supported.
        if platform.system().lower() == "windows":
            self.application_discovery = (
                WindowsApplicationDiscovery()
            )

            self.application_index = ApplicationIndex(
                self.application_discovery
            )

            self.application_resolver = ApplicationResolver(
                registry=self.application_registry,
                index=self.application_index,
            )

        

        self.application_catalog = ApplicationCatalogService(
            registry=self.application_registry,
            index=self.application_index,
            resolver=self.application_resolver,
        )

        self.website_launcher = WebsiteLauncher()

        self.command_router = NaturalLanguageCommandRouter(
            self.application_registry
        )

        self.command_executor = create_command_executor(
            website_launcher=self.website_launcher,
            application_registry=self.application_registry,
            application_resolver=self.application_resolver,
        )
        # --------------------------------------------------
        # Main assistant with automation integration
        # --------------------------------------------------
        self.assistant = FridayAssistant(
            ai_provider=self.ai_provider,
            conversation_manager=self.conversation_manager,
            user_memory_repository=self.user_memory_repository,
            command_router=self.command_router,
            command_executor=self.command_executor,
            memory_extractor=self.memory_extractor,
        )
        # --------------------------------------------------
        # Voice assistant services
        # --------------------------------------------------
        self.voice_assistant = None

        if settings.VOICE_ENABLED:
            configured_voice = create_configured_voice_providers(
                settings
            )

            if configured_voice is not None:
                recognition_provider = (
                    configured_voice.create_recognition_provider()
                )

                synthesis_provider = (
                    configured_voice.create_synthesis_provider()
                )

                audio_capture = AudioCapture(
                    sample_rate=settings.VOICE_SAMPLE_RATE,
                    channels=1,
                )

                speech_to_text = SpeechToTextService(
                    audio_capture=audio_capture,
                    recognition_provider=recognition_provider,
                )

                # Reuse the shared router and command executor.
                self.voice_assistant = VoiceAssistantService(
                    speech_to_text=speech_to_text,
                    speech_synthesis=synthesis_provider,
                    assistant=self.assistant,
                    command_router=self.command_router,
                    command_executor=self.command_executor,
                )

                logger.info(
                    "Voice assistant services initialized."
                )

        # --------------------------------------------------
        # Register application services
        # --------------------------------------------------
        self.services.register(
            "assistant",
            self.assistant,
        )

        self.services.register(
            "event_bus",
            self.event_bus,
        )

        self.services.register(
            "health_monitor",
            self.health_monitor,
        )

        self.services.register(
            "database",
            self.database,
        )

        self.services.register(
            "settings_store",
            self.settings_store,
        )

        self.services.register(
            "preferences_manager",
            self.preferences_manager,
        )

        self.services.register(
            "user_memory_repository",
            self.user_memory_repository,
        )

        self.services.register(
            "application_registry",
            self.application_registry,
        )

        self.services.register(
            "application_catalog",
            self.application_catalog,
        )

        self.services.register(
            "command_router",
            self.command_router,
        )

        self.services.register(
            "command_executor",
            self.command_executor,
        )

        self.services.register(
            "conversation_repository",
            self.conversation_repository,
        )

        self.services.register(
            "conversation_manager",
            self.conversation_manager,
        )

        self.services.register(
            "conversation_transfer",
            self.conversation_transfer,
        )

        if self.ai_provider is not None:
            self.services.register(
                "ai_provider",
                self.ai_provider,
            )

        if self.voice_assistant is not None:
            self.services.register(
                "voice_assistant",
                self.voice_assistant,
            )

        # --------------------------------------------------
        # Application lifecycle
        # --------------------------------------------------
        self.lifecycle = ApplicationLifecycle(self.event_bus)

        # --------------------------------------------------
        # Health checks
        # --------------------------------------------------
        self.health_monitor.register_check(
            "assistant",
            lambda: self.assistant.is_running,
        )

        self.health_monitor.register_check(
            "database",
            self.database.health_check,
        )

        self._started = False

    def start(self):
        """Start FRIDAY and initialize all required services."""

        if (
            self._started
            or self.lifecycle.state != ApplicationLifecycle.STOPPED
        ):
            raise RuntimeError(
                "FRIDAY is already running or transitioning."
            )

        try:
            self.lifecycle.startup()

            # Prepare the application catalogue during startup.
            self.application_catalog.refresh_if_stale()

            # Initialize database before using database-backed services.
            self.database.initialize()

            # Load persisted user preferences and apply them to live services.
            try:
                preferences = self.preferences_manager.load()
                self.preferences_manager.apply_to_services(
                    preferences,
                    assistant=self.assistant,
                    voice_assistant=self.voice_assistant,
                )
            except Exception:
                logger.warning(
                    "Could not apply persisted preferences during startup.",
                    exc_info=True,
                )

            # Restore the previously active conversation.
            restored = (
                self.conversation_manager.restore_active_conversation()
            )

            if restored:
                logger.info(
                    "Previous active conversation restored."
                )
            else:
                logger.info(
                    "No previous active conversation found."
                )

            # Start the main assistant.
            self.assistant.start()

            # Create a conversation only if none was restored or created.
            if (
                self.conversation_manager.get_active_conversation()
                is None
            ):
                self.conversation_manager.start_conversation()
                logger.info("New conversation created.")

            # Mark application as ready.
            self.lifecycle.mark_ready()
            self._started = True

            health = self.health_monitor.run_checks()

            logger.info(
                "Health status: %s",
                health["status"],
            )

            return {
                "name": self.assistant.name,
                "environment": settings.APP_ENV,
                "health": health,
                "services": self.services.list_services(),
            }

        except Exception:
            logger.exception("FRIDAY startup failed.")
            self._cleanup()
            raise

    def _cleanup(self) -> None:
        """Safely stop application services."""

        # Stop voice services before stopping the main assistant.
        if self.voice_assistant is not None:
            try:
                self.voice_assistant.stop()
            except Exception:
                logger.exception(
                    "Voice assistant cleanup failed."
                )

        try:
            self.assistant.stop()
        except Exception:
            logger.exception("Assistant cleanup failed.")

        try:
            self.database.close()
        except Exception:
            logger.exception("Database cleanup failed.")

        finally:
            self._started = False

            try:
                self.lifecycle.shutdown()
            except Exception:
                logger.exception(
                    "Lifecycle shutdown failed."
                )

    def shutdown(self) -> None:
        """Shut down FRIDAY safely."""

        if (
            not self._started
            and self.lifecycle.state == ApplicationLifecycle.STOPPED
        ):
            return

        self._cleanup()

    def restart(self):
        """Restart the FRIDAY application."""

        logger.info("FRIDAY restart requested.")

        self.shutdown()

        return self.start()
