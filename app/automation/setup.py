
from __future__ import annotations

import platform

from app.automation.application_discovery import (
    WindowsApplicationDiscovery,
)
from app.automation.application_index import ApplicationIndex
from app.automation.application_launcher import ApplicationLauncher
from app.automation.application_registry import ApplicationRegistry
from app.automation.application_resolver import ApplicationResolver
from app.automation.default_applications import (
    create_default_application_registry,
)
from app.automation.executor import CommandExecutor
from app.automation.registry import CommandRegistry
from app.automation.website_launcher import WebsiteLauncher


def create_command_executor(
    website_launcher: WebsiteLauncher | None = None,
    application_launcher: ApplicationLauncher | None = None,
    application_registry: ApplicationRegistry | None = None,
    application_resolver: ApplicationResolver | None = None,
) -> CommandExecutor:
    """Create the command executor with website and application actions."""

    command_registry = CommandRegistry()

    website_service = (
        website_launcher
        if website_launcher is not None
        else WebsiteLauncher()
    )

    if application_launcher is None:
        app_registry = (
            application_registry
            if application_registry is not None
            else create_default_application_registry()
        )

        resolver = application_resolver

        if resolver is None and platform.system().lower() == "windows":
            discovery = WindowsApplicationDiscovery()
            application_index = ApplicationIndex(discovery)

            resolver = ApplicationResolver(
                registry=app_registry,
                index=application_index,
            )

            resolver.refresh()

        application_service = ApplicationLauncher(
            registry=app_registry,
            application_resolver=resolver,
            website_launcher=website_service,
        )

    else:
        application_service = application_launcher

    command_registry.register(
        "website.open",
        website_service.open_website,
    )

    command_registry.register(
        "application.open",
        application_service.open_application,
    )

    return CommandExecutor(command_registry)
