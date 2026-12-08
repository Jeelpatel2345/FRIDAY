
from app.automation.models import ActionRequest
from app.automation.website_launcher import WebsiteLauncher
from app.automation.setup import create_command_executor


class FakeBrowser:
    def __init__(self, result=True):
        self.result = result
        self.opened_urls = []

    def open(self, url, new=0):
        self.opened_urls.append((url, new))
        return self.result


def test_open_youtube():
    browser = FakeBrowser()
    launcher = WebsiteLauncher(browser)

    result = launcher.open_website(
        {"url": "https://www.youtube.com"}
    )

    assert result.success is True
    assert len(browser.opened_urls) == 1

from urllib.parse import urlsplit

from app.automation.default_applications import (
    create_default_application_registry,
)


def test_all_default_application_websites_are_approved():
    browser = FakeBrowser()
    launcher = WebsiteLauncher(browser)

    registry = create_default_application_registry()

    applications = registry.list_applications()

    for application in applications:
        if application.website_url is None:
            continue

        result = launcher.open_website(
            {"url": application.website_url}
        )

        assert result.success is True, (
            f"Website rejected for {application.display_name}: "
            f"{application.website_url}"
        )

        hostname = urlsplit(application.website_url).hostname

        assert hostname in WebsiteLauncher.APPROVED_HOSTS
    
    
def test_reject_invalid_port():
    launcher = WebsiteLauncher(FakeBrowser())

    result = launcher.open_website(
        {"url": "https://www.youtube.com:invalid"}
    )

    assert result.success is False
    assert result.message == "Unable to open the requested website."


def test_open_google():
    browser = FakeBrowser()
    launcher = WebsiteLauncher(browser)

    result = launcher.open_website(
        {"url": "https://www.google.com"}
    )

    assert result.success is True


def test_open_whatsapp_web():
    browser = FakeBrowser()
    launcher = WebsiteLauncher(browser)

    result = launcher.open_website(
        {"url": "https://web.whatsapp.com"}
    )

    assert result.success is True


def test_reject_http_url():
    launcher = WebsiteLauncher(FakeBrowser())

    result = launcher.open_website(
        {"url": "http://www.youtube.com"}
    )

    assert result.success is False


def test_reject_unknown_website():
    launcher = WebsiteLauncher(FakeBrowser())

    result = launcher.open_website(
        {"url": "https://example.com"}
    )

    assert result.success is False


def test_reject_missing_url():
    launcher = WebsiteLauncher(FakeBrowser())

    result = launcher.open_website({})

    assert result.success is False


def test_reject_invalid_parameters():
    launcher = WebsiteLauncher(FakeBrowser())

    result = launcher.open_website("youtube")

    assert result.success is False


def test_reject_url_with_credentials():
    launcher = WebsiteLauncher(FakeBrowser())

    result = launcher.open_website(
        {"url": "https://user:password@www.youtube.com"}
    )

    assert result.success is False


def test_browser_failure():
    launcher = WebsiteLauncher(FakeBrowser(result=False))

    result = launcher.open_website(
        {"url": "https://www.youtube.com"}
    )

    assert result.success is False


def test_executor_website_integration():
    browser = FakeBrowser()
    launcher = WebsiteLauncher(browser)

    executor = create_command_executor(launcher)

    result = executor.execute(
        ActionRequest(
            action="website.open",
            parameters={"url": "https://www.youtube.com"},
        )
    )

    assert result.success is True
    assert browser.opened_urls[0][0] == "https://www.youtube.com"
