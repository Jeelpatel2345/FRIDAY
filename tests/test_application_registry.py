
import pytest

from app.automation.application_registry import (
    ApplicationDefinition,
    ApplicationRegistry,
    normalize_alias,
)
from app.automation.default_applications import (
    create_default_application_registry,
)
from app.automation.registry import CommandRegistry


def test_register_application():
    registry = ApplicationRegistry()

    application = ApplicationDefinition(
        app_id="chrome",
        display_name="Google Chrome",
        aliases=("chrome",),
    )

    registry.register(application)

    assert registry.get("chrome") == application


def test_normalize_alias_rejects_non_string():
    with pytest.raises(TypeError):
        normalize_alias(None)


def test_application_id_rejects_non_string():
    with pytest.raises(TypeError):
        ApplicationDefinition(
            app_id=None,
            display_name="Chrome",
        )


def test_display_name_rejects_non_string():
    with pytest.raises(TypeError):
        ApplicationDefinition(
            app_id="chrome",
            display_name=None,
        )


def test_aliases_reject_invalid_type():
    with pytest.raises(TypeError):
        ApplicationDefinition(
            app_id="chrome",
            display_name="Chrome",
            aliases="browser",
        )


def test_empty_alias_is_rejected():
    with pytest.raises(ValueError):
        ApplicationDefinition(
            app_id="chrome",
            display_name="Chrome",
            aliases=(" ",),
        )


def test_duplicate_normalized_aliases_are_removed():
    application = ApplicationDefinition(
        app_id="chrome",
        display_name="Chrome",
        aliases=("Browser", " browser ", "BROWSER"),
    )

    assert application.aliases == ("browser",)


def test_executable_hint_rejects_non_string():
    with pytest.raises(TypeError):
        ApplicationDefinition(
            app_id="chrome",
            display_name="Chrome",
            executable_hint=123,
        )


def test_empty_executable_hint_is_rejected():
    with pytest.raises(ValueError):
        ApplicationDefinition(
            app_id="chrome",
            display_name="Chrome",
            executable_hint=" ",
        )


def test_website_url_rejects_non_string():
    with pytest.raises(TypeError):
        ApplicationDefinition(
            app_id="chrome",
            display_name="Chrome",
            website_url=123,
        )


def test_register_rejects_invalid_application_object():
    registry = ApplicationRegistry()

    with pytest.raises(TypeError):
        registry.register(None)


def test_resolve_returns_none_for_non_string():
    registry = ApplicationRegistry()

    assert registry.resolve(None) is None


def test_get_returns_none_for_non_string():
    registry = ApplicationRegistry()

    assert registry.get(None) is None

def test_command_registry_rejects_empty_action_names():
    registry = CommandRegistry()

    for action in ("", " ", "\t"):
        with pytest.raises(ValueError):
            registry.register(action, lambda parameters: None)


def test_command_registry_rejects_non_callable_handler():
    registry = CommandRegistry()

    with pytest.raises(TypeError):
        registry.register("test", None)


def test_command_registry_unregister_rejects_non_string():
    registry = CommandRegistry()

    with pytest.raises(TypeError):
        registry.unregister(123)


def test_command_registry_unregister_returns_false_for_unknown_action():
    registry = CommandRegistry()

    assert registry.unregister("unknown") is False


def test_command_registry_get_handler_returns_none_for_non_string():
    registry = CommandRegistry()

    assert registry.get_handler(123) is None


def test_resolve_application_by_display_name():
    registry = create_default_application_registry()

    application = registry.resolve("Google Chrome")

    assert application is not None
    assert application.app_id == "google_chrome"


def test_resolve_application_by_alias():
    registry = create_default_application_registry()

    application = registry.resolve("vscode")

    assert application is not None
    assert application.app_id == "visual_studio_code"


def test_resolve_alias_ignores_case_and_extra_spaces():
    registry = create_default_application_registry()

    application = registry.resolve("  VS   CODE  ")

    assert application is not None
    assert application.app_id == "visual_studio_code"


def test_resolve_unknown_application():
    registry = create_default_application_registry()

    assert registry.resolve("unknown application") is None


def test_duplicate_application_id():
    registry = ApplicationRegistry()

    application = ApplicationDefinition(
        app_id="chrome",
        display_name="Chrome",
    )

    registry.register(application)

    with pytest.raises(ValueError):
        registry.register(application)


def test_duplicate_alias_is_rejected():
    registry = ApplicationRegistry()

    registry.register(
        ApplicationDefinition(
            app_id="chrome",
            display_name="Chrome",
            aliases=("browser",),
        )
    )

    with pytest.raises(ValueError):
        registry.register(
            ApplicationDefinition(
                app_id="other_browser",
                display_name="Other Browser",
                aliases=("browser",),
            )
        )


def test_empty_application_name_is_rejected():
    with pytest.raises(ValueError):
        ApplicationDefinition(
            app_id="chrome",
            display_name=" ",
        )


def test_invalid_application_id_is_rejected():
    with pytest.raises(ValueError):
        ApplicationDefinition(
            app_id="invalid app",
            display_name="Invalid",
        )


def test_executable_path_is_rejected():
    with pytest.raises(ValueError):
        ApplicationDefinition(
            app_id="chrome",
            display_name="Chrome",
            executable_hint="C:\\Program Files\\Chrome\\chrome.exe",
        )


def test_non_https_website_is_rejected():
    with pytest.raises(ValueError):
        ApplicationDefinition(
            app_id="youtube",
            display_name="YouTube",
            website_url="http://example.com",
        )


def test_list_applications():
    registry = create_default_application_registry()

    applications = registry.list_applications()

    assert len(applications) == 8

    spotify = next(
    app for app in applications
    if app.app_id == "spotify"
)

    assert spotify.display_name == "Spotify"
    assert spotify.website_url == "https://open.spotify.com"


def test_unregister_application():
    registry = create_default_application_registry()

    assert registry.unregister("google_chrome") is True
    assert registry.resolve("chrome") is None


def test_default_website_information():
    registry = create_default_application_registry()

    youtube = registry.resolve("youtube")

    assert youtube is not None
    assert youtube.website_url == "https://www.youtube.com"


def test_default_desktop_information():
    registry = create_default_application_registry()

    calculator = registry.resolve("calculator")

    assert calculator is not None
    assert calculator.executable_hint == "calc.exe"
