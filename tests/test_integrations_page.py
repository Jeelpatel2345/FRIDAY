
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from app.ui.pages.integrations_page import IntegrationsPage


@pytest.fixture(scope="module")
def qt_app():
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def page(qt_app):
    widget = IntegrationsPage()
    yield widget
    widget.close()
    widget.deleteLater()


class FakeRegistry:
    def __init__(self, applications=None):
        self.applications = applications or []

    def list_applications(self):
        return self.applications


class FakeCatalog:
    def __init__(self, applications=None, error=None):
        self.applications = applications or []
        self.error = error
        self.refresh_count = 0

    def list_applications(self):
        return self.applications

    def refresh(self):
        self.refresh_count += 1
        if self.error:
            raise self.error


class FakeExecutor:
    def __init__(self, result=None):
        self.calls = []
        self.result = result or SimpleNamespace(
            message="Action completed successfully."
        )

    def execute(self, request):
        self.calls.append(request)
        return self.result


def app_definition(app_id, display_name):
    return SimpleNamespace(
        app_id=app_id,
        display_name=display_name,
    )


def discovered_app(display_name):
    return SimpleNamespace(display_name=display_name)


def test_initial_page_builds_widgets(page):
    assert page.refresh_button.text() == "↻  Refresh Catalog"
    assert page.launch_app_btn.text() == "▶  Launch Selected Application"
    assert page.launch_web_btn.text() == "◎  Open Selected Website"
    assert page.app_list.count() == 0
    assert page.web_list.count() == 0


def test_bind_services_refreshes_page(page):
    registry = FakeRegistry([app_definition("chrome", "Google Chrome")])
    catalog = FakeCatalog([discovered_app("Firefox")])
    executor = FakeExecutor()
    assistant = SimpleNamespace(ai_provider=object())
    voice = object()

    page.bind_services(
        registry=registry,
        catalog=catalog,
        executor=executor,
        assistant=assistant,
        voice_assistant=voice,
    )

    assert len(page._all_apps) == 2
    assert page.app_list.count() == 2
    assert "Connected" in page.integration_status_label.text()
    assert "Ready" in page.integration_status_label.text()


def test_refresh_without_services(page):
    page.refresh()

    status = page.integration_status_label.text()

    assert "Not Configured" in status
    assert "Disabled / Unavailable" in status
    assert "Unavailable" in status
    assert page.app_list.count() == 0


def test_refresh_handles_missing_ai_provider(page):
    page._assistant = SimpleNamespace(ai_provider=None)

    page.refresh()

    assert "Not Configured" in page.integration_status_label.text()


def test_refresh_handles_registered_and_discovered_apps(page):
    page._registry = FakeRegistry([
        app_definition("chrome", "Google Chrome"),
        app_definition("vscode", "Visual Studio Code"),
    ])
    page._catalog = FakeCatalog([
        discovered_app("Google Chrome"),
        discovered_app("Firefox"),
        discovered_app("Notepad"),
    ])

    page.refresh()

    # Duplicate discovered Google Chrome is skipped.
    assert len(page._all_apps) == 4
    assert page.app_list.count() == 4

    labels = [
        page.app_list.item(index).text()
        for index in range(page.app_list.count())
    ]
    assert any("[registered: chrome]" in label for label in labels)
    assert any("[Start Menu]" in label for label in labels)


def test_refresh_without_registry_and_catalog(page):
    page._registry = None
    page._catalog = None

    page.refresh()

    assert page._all_apps == []
    assert page.app_list.count() == 0


def test_refresh_deduplicates_website_urls(page):
    page.refresh()

    urls = [
        page.web_list.item(index).data(Qt.ItemDataRole.UserRole)
        for index in range(page.web_list.count())
    ]

    assert len(urls) == len(set(urls))
    assert "https://open.spotify.com" in urls


def test_refresh_does_not_duplicate_spotify(page, monkeypatch):
    from app.automation.command_router import NaturalLanguageCommandRouter

    monkeypatch.setattr(
        NaturalLanguageCommandRouter,
        "WEBSITE_ALIASES",
        {
            "spotify": "https://open.spotify.com",
            "music": "https://open.spotify.com",
        },
    )

    page.refresh()

    urls = [
        page.web_list.item(index).data(Qt.ItemDataRole.UserRole)
        for index in range(page.web_list.count())
    ]

    assert urls.count("https://open.spotify.com") == 1


def test_app_filter_matches_name(page):
    page._all_apps = [
        ("Google Chrome [registered: chrome]", "chrome", "google chrome"),
        ("Firefox [Start Menu]", "Firefox", "firefox"),
    ]

    page.app_filter.setText("fire")

    assert page.app_list.count() == 1
    assert page.app_list.item(0).data(Qt.ItemDataRole.UserRole) == "Firefox"


def test_app_filter_matches_label(page):
    page._all_apps = [
        ("Visual Studio Code [registered: vscode]", "vscode", "visual studio code"),
    ]

    page.app_filter.setText("registered")

    assert page.app_list.count() == 1


def test_app_filter_is_case_insensitive_and_trims_spaces(page):
    page._all_apps = [
        ("Google Chrome [registered: chrome]", "chrome", "google chrome"),
    ]

    page.app_filter.setText("  GOOGLE  ")

    assert page.app_list.count() == 1


def test_app_filter_no_matches(page):
    page._all_apps = [
        ("Google Chrome [registered: chrome]", "chrome", "google chrome"),
    ]

    page.app_filter.setText("not-found")

    assert page.app_list.count() == 0



def test_app_filter_empty_query_shows_all(page):
    page._all_apps = [
        ("Chrome", "chrome", "chrome"),
        ("Firefox", "firefox", "firefox"),
    ]

    page._apply_app_filter()

    assert page.app_list.count() == 2



def test_launch_app_without_selection(page):
    executor = FakeExecutor()
    page._executor = executor

    page._launch_selected_app()

    assert executor.calls == []


def test_launch_app_without_executor(page):
    page._all_apps = [("Chrome", "chrome", "chrome")]
    page._apply_app_filter()

    page._launch_selected_app()

    assert page.app_list.count() == 1


def test_launch_selected_app(page):
    executor = FakeExecutor(
        SimpleNamespace(message="Chrome launch requested.")
    )
    page._executor = executor
    page._all_apps = [("Chrome", "chrome", "chrome")]
    page._apply_app_filter()

    messages = []
    page.status_message.connect(messages.append)

    page.app_list.setCurrentRow(0)
    page._launch_selected_app()

    assert len(executor.calls) == 1
    request = executor.calls[0]
    assert request.action == "application.open"
    assert request.parameters == {"app_id": "chrome"}
    assert messages == ["Chrome launch requested."]


def test_launch_selected_website_without_selection(page):
    executor = FakeExecutor()
    page._executor = executor

    page._launch_selected_website()

    assert executor.calls == []


def test_launch_selected_website_without_executor(page):
    page._executor = None

    page._launch_selected_website()

    assert page.web_list.count() == 0


def test_launch_selected_website(page):
    executor = FakeExecutor(
        SimpleNamespace(message="Website opened.")
    )
    page._executor = executor

    page.refresh()
    messages = []
    page.status_message.connect(messages.append)

    page.web_list.setCurrentRow(0)
    selected_url = page.web_list.currentItem().data(
        Qt.ItemDataRole.UserRole
    )

    page._launch_selected_website()

    assert len(executor.calls) == 1
    request = executor.calls[0]
    assert request.action == "website.open"
    assert request.parameters == {"url": selected_url}
    assert messages == ["Website opened."]


def test_refresh_catalog_refreshes_catalog_and_emits_status(page):
    catalog = FakeCatalog()
    page._catalog = catalog

    messages = []
    page.status_message.connect(messages.append)

    page.refresh_catalog()

    assert catalog.refresh_count == 1
    assert messages == ["Application catalog refreshed."]


def test_refresh_catalog_without_catalog(page):
    messages = []
    page.status_message.connect(messages.append)

    page.refresh_catalog()

    assert messages == ["Application catalog refreshed."]


def test_refresh_catalog_swallows_catalog_error(page):
    catalog = FakeCatalog(error=RuntimeError("Refresh failed"))
    page._catalog = catalog

    messages = []
    page.status_message.connect(messages.append)

    page.refresh_catalog()

    assert catalog.refresh_count == 1
    assert messages == ["Application catalog refreshed."]
