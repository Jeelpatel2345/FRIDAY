
from app.automation.application_registry import (
    ApplicationDefinition,
    ApplicationRegistry,
)


def create_default_application_registry() -> ApplicationRegistry:
    """Create the initial catalogue of recognizable applications."""

    registry = ApplicationRegistry()

    applications = [
        ApplicationDefinition(
            app_id="google_chrome",
            display_name="Google Chrome",
            aliases=("chrome", "google chrome browser"),
            executable_hint="chrome.exe",
            website_url="https://www.google.com/chrome/",
        ),
        ApplicationDefinition(
            app_id="visual_studio_code",
            display_name="Visual Studio Code",
            aliases=("vs code", "vscode", "code editor"),
            executable_hint="code.exe",
            website_url="https://code.visualstudio.com/",
        ),
        ApplicationDefinition(
            app_id="whatsapp",
            display_name="WhatsApp",
            aliases=("whatsapp desktop", "wa"),
            executable_hint="WhatsApp.exe",
            website_url="https://web.whatsapp.com",
        ),
        ApplicationDefinition(
            app_id="calculator",
            display_name="Calculator",
            aliases=("calc", "windows calculator"),
            executable_hint="calc.exe",
        ),
        ApplicationDefinition(
            app_id="notepad",
            display_name="Notepad",
            aliases=("text editor", "windows notepad"),
            executable_hint="notepad.exe",
        ),
        ApplicationDefinition(
            app_id="youtube",
            display_name="YouTube",
            aliases=("yt", "youtube website"),
            website_url="https://www.youtube.com",
        ),
        ApplicationDefinition(
            app_id="google",
            display_name="Google",
            aliases=("google search", "google website"),
            website_url="https://www.google.com",
        ),
        ApplicationDefinition(
            app_id="spotify",
            display_name="Spotify",
            aliases=("spotify app", "spotify music"),
            executable_hint="Spotify.exe",
            website_url="https://open.spotify.com",
        ),
    ]

    for application in applications:
        registry.register(application)

    return registry
