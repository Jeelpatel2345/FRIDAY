from typing import Any

from app.automation.application_launcher import ApplicationLauncher
from app.automation.application_registry import (
    ApplicationDefinition,
    ApplicationRegistry,
)
from app.automation.command_router import NaturalLanguageCommandRouter
from app.automation.default_applications import (
    create_default_application_registry,
)
from app.automation.setup import create_command_executor
from app.automation.website_launcher import WebsiteLauncher


def create_registry() -> ApplicationRegistry:
    registry = ApplicationRegistry()

    registry.register(
        ApplicationDefinition(
            app_id="google_chrome",
            display_name="Google Chrome",
            aliases=("chrome", "google chrome"),
            executable_hint="chrome.exe",
        )
    )

    registry.register(
        ApplicationDefinition(
            app_id="visual_studio_code",
            display_name="Visual Studio Code",
            aliases=("vscode", "vs code", "visual studio code"),
            executable_hint="code.exe",
        )
    )

    registry.register(
        ApplicationDefinition(
            app_id="calculator",
            display_name="Calculator",
            aliases=("calculator", "calc"),
            executable_hint="calc.exe",
        )
    )

    return registry


class FakeBrowser:
    def __init__(self) -> None:
        self.opened_urls: list[str] = []

    def open(self, url: str, new: int = 0) -> bool:
        self.opened_urls.append(url)
        return True


class FakeProcess:
    pass


# ---------------------------------------------------------------------------
# Application routing tests
# ---------------------------------------------------------------------------

def test_route_open_chrome() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("open Chrome")

    assert result is not None
    assert result.action == "application.open"
    assert result.parameters == {"app_id": "google_chrome"}


def test_route_launch_vscode() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("launch VS Code")

    assert result is not None
    assert result.action == "application.open"
    assert result.parameters == {"app_id": "visual_studio_code"}


def test_route_open_calculator() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("open calculator")

    assert result is not None
    assert result.parameters == {"app_id": "calculator"}


def test_unknown_application_is_routed_to_hybrid_launcher() -> None:
    router = NaturalLanguageCommandRouter(create_default_application_registry())

    result = router.route("open spotify")

    assert result is not None
    assert result.action == "application.open"
    assert result.parameters == {"app_id": "spotify"}


def test_unknown_application_with_polite_prefix_is_routed() -> None:
    router = NaturalLanguageCommandRouter(create_default_application_registry())

    result = router.route("please open spotify")

    assert result is not None
    assert result.action == "application.open"
    assert result.parameters == {"app_id": "spotify"}


# ---------------------------------------------------------------------------
# Website routing tests
# ---------------------------------------------------------------------------

def test_route_open_youtube() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("open YouTube")

    assert result is not None
    assert result.action == "website.open"
    assert result.parameters["url"] == "https://www.youtube.com"


def test_route_go_to_google() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("go to Google")

    assert result is not None
    assert result.action == "website.open"
    assert result.parameters["url"] == "https://www.google.com"


def test_route_visit_whatsapp_web() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("visit WhatsApp Web")

    assert result is not None
    assert result.action == "website.open"
    assert result.parameters["url"] == "https://web.whatsapp.com"


def test_route_direct_website_alias() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("YouTube")

    assert result is not None
    assert result.action == "website.open"
    assert result.parameters == {
        "url": "https://www.youtube.com"
    }


# ---------------------------------------------------------------------------
# Search routing tests
# ---------------------------------------------------------------------------

def test_route_youtube_search() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("search youtube for Python tutorials")

    assert result is not None
    assert result.action == "website.open"
    assert result.parameters == {
        "url": (
            "https://www.youtube.com/results?"
            "search_query=python+tutorials"
        )
    }


def test_route_google_search() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("search google for Python programming")

    assert result is not None
    assert result.action == "website.open"
    assert result.parameters == {
        "url": (
            "https://www.google.com/search?"
            "q=python+programming"
        )
    }


def test_route_google_search_encodes_special_characters() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("search for C++ tutorials")

    assert result is not None
    assert result.action == "website.open"
    assert result.parameters == {
        "url": "https://www.google.com/search?q=c%2B%2B+tutorials"
    }


def test_route_youtube_search_encodes_special_characters() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("search youtube for C++ tutorials")

    assert result is not None
    assert result.action == "website.open"
    assert result.parameters == {
        "url": (
            "https://www.youtube.com/results?"
            "search_query=c%2B%2B+tutorials"
        )
    }


# ---------------------------------------------------------------------------
# Natural language and invalid input tests
# ---------------------------------------------------------------------------

def test_route_polite_request() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("Please open Chrome")

    assert result is not None
    assert result.action == "application.open"


def test_route_request_with_question_mark() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    result = router.route("Can you open Chrome?")

    assert result is not None
    assert result.parameters == {"app_id": "google_chrome"}


def test_arbitrary_terminal_command_is_not_routed() -> None:
    router = NaturalLanguageCommandRouter(create_default_application_registry())

    result = router.route("delete all files")

    assert result is None


def test_unknown_website_is_not_routed() -> None:
    router = NaturalLanguageCommandRouter(create_default_application_registry())

    result = router.route("visit unknownwebsite")

    assert result is None


def test_unrecognized_sentence_is_not_routed() -> None:
    router = NaturalLanguageCommandRouter(create_default_application_registry())

    result = router.route("what is the weather today")

    assert result is None


def test_empty_input_is_not_routed() -> None:
    router = NaturalLanguageCommandRouter(create_default_application_registry())

    assert router.route("") is None
    assert router.route("   ") is None


def test_route_rejects_non_string_input() -> None:
    router = NaturalLanguageCommandRouter(create_registry())

    assert router.route(None) is None
    assert router.route(123) is None
    assert router.route([]) is None


# ---------------------------------------------------------------------------
# End-to-end application launcher tests
# ---------------------------------------------------------------------------

def test_end_to_end_spotify_launches_desktop_when_installed() -> None:
    registry = create_default_application_registry()
    browser = FakeBrowser()
    launched_commands: list[tuple[list[str], dict[str, Any]]] = []

    def fake_popen(
        command: list[str],
        **kwargs: Any,
    ) -> FakeProcess:
        launched_commands.append((command, kwargs))
        return FakeProcess()

    launcher = ApplicationLauncher(
        registry=registry,
        which=lambda name: r"C:\Apps\Spotify.exe",
        popen=fake_popen,
        platform_name="Linux",
        website_launcher=WebsiteLauncher(browser=browser),
    )

    router = NaturalLanguageCommandRouter(registry)
    executor = create_command_executor(
        application_launcher=launcher,
    )

    request = router.route("open Spotify")

    assert request is not None
    assert request.action == "application.open"

    result = executor.execute(request)

    assert result.success is True
    assert result.message == "Opening Spotify."
    assert len(launched_commands) == 1
    assert launched_commands[0][1]["shell"] is False
    assert browser.opened_urls == []


def test_end_to_end_spotify_uses_website_when_desktop_missing() -> None:
    registry = create_default_application_registry()
    browser = FakeBrowser()

    launcher = ApplicationLauncher(
        registry=registry,
        which=lambda name: None,
        platform_name="Linux",
        website_launcher=WebsiteLauncher(browser=browser),
    )

    router = NaturalLanguageCommandRouter(registry)
    executor = create_command_executor(
        application_launcher=launcher,
    )

    request = router.route("open Spotify")

    assert request is not None
    assert request.action == "application.open"

    result = executor.execute(request)

    assert result.success is True
    assert "not installed" in result.message.lower()
    assert "website instead" in result.message.lower()
    assert browser.opened_urls == [
        "https://open.spotify.com"
    ]


def test_end_to_end_unknown_application_uses_google_search_fallback() -> None:
    registry = create_default_application_registry()
    browser = FakeBrowser()

    launcher = ApplicationLauncher(
        registry=registry,
        which=lambda name: None,
        platform_name="Linux",
        website_launcher=WebsiteLauncher(browser=browser),
    )

    router = NaturalLanguageCommandRouter(registry)
    executor = create_command_executor(
        application_launcher=launcher,
    )

    request = router.route("open unknown application")

    assert request is not None
    assert request.action == "application.open"

    result = executor.execute(request)

    expected_url = (
        "https://www.google.com/search?"
        "q=unknown+application+official+website"
    )

    assert result.success is True
    assert result.data["website_fallback"] is True
    assert result.data["fallback_type"] == "google_search"
    assert result.data["website_url"] == expected_url
    assert browser.opened_urls == [expected_url]
