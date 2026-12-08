from app.automation import (
    ActionResult,
    NaturalLanguageCommandRouter,
    create_default_application_registry,
)
from scripts.chat_test import process_user_message

from app.automation import ApplicationLauncher, WebsiteLauncher
from app.automation.setup import create_command_executor

class FakeAssistant:
    def __init__(self):
        self.received_messages = []

    def respond(self, message):
        self.received_messages.append(message)
        return "AI response"


class FakeExecutor:
    def __init__(self):
        self.received_requests = []

    def execute(self, request):
        self.received_requests.append(request)
        return ActionResult(
            success=True,
            message="Action completed successfully.",
        )


def create_router():
    registry = create_default_application_registry()
    return NaturalLanguageCommandRouter(registry)
class FakeBrowser:
    def __init__(self, result=True):
        self.result = result
        self.opened_urls = []

    def open(self, url, new=0):
        self.opened_urls.append((url, new))
        return self.result


def create_real_executor(
    *,
    application_popen=None,
    browser=None,
):
    registry = create_default_application_registry()

    application_launcher = ApplicationLauncher(
        registry,
        which=lambda executable: (
            f"/mock/bin/{executable}"
            if executable == "calc.exe"
            else None
        ),
        popen=application_popen or (lambda *args, **kwargs: None),
        platform_name="linux",
    )

    website_launcher = WebsiteLauncher(
        browser=browser or FakeBrowser()
    )

    return (
        NaturalLanguageCommandRouter(registry),
        create_command_executor(
            website_launcher=website_launcher,
            application_launcher=application_launcher,
        ),
    )

def test_recognized_website_request_uses_executor(capsys):
    assistant = FakeAssistant()
    executor = FakeExecutor()
    router = create_router()

    process_user_message(
        "open YouTube",
        assistant,
        router,
        executor,
    )

    output = capsys.readouterr().out

    assert len(executor.received_requests) == 1
    assert executor.received_requests[0].action == "website.open"
    assert executor.received_requests[0].parameters["url"] == (
        "https://www.youtube.com"
    )
    assert assistant.received_messages == []
    assert "Action completed successfully." in output

def test_real_executor_launches_registered_application(capsys):
    assistant = FakeAssistant()
    launched = []

    def fake_popen(*args, **kwargs):
        launched.append((args, kwargs))

    router, executor = create_real_executor(
        application_popen=fake_popen,
    )

    process_user_message(
        "launch calculator",
        assistant,
        router,
        executor,
    )

    output = capsys.readouterr().out

    assert len(launched) == 1
    assert launched[0][0][0] == ["/mock/bin/calc.exe"]
    assert launched[0][1]["shell"] is False
    assert "Opening Calculator." in output
    assert assistant.received_messages == []


def test_real_executor_opens_approved_website(capsys):
    assistant = FakeAssistant()
    browser = FakeBrowser(result=True)

    router, executor = create_real_executor(
        browser=browser,
    )

    process_user_message(
        "open YouTube",
        assistant,
        router,
        executor,
    )

    output = capsys.readouterr().out

    assert browser.opened_urls == [
        ("https://www.youtube.com", 2)
    ]
    assert "Opened www.youtube.com successfully." in output
    assert assistant.received_messages == []


def test_real_executor_displays_application_launch_failure(capsys):
    assistant = FakeAssistant()

    def failing_popen(*args, **kwargs):
        raise OSError("Mock application launch failure")

    router, executor = create_real_executor(
        application_popen=failing_popen,
    )

    process_user_message(
        "launch calculator",
        assistant,
        router,
        executor,
    )

    output = capsys.readouterr().out

    assert "Could not launch Calculator" in output
    assert assistant.received_messages == []


def test_real_executor_displays_website_launch_failure(capsys):
    assistant = FakeAssistant()
    browser = FakeBrowser(result=False)

    router, executor = create_real_executor(
        browser=browser,
    )

    process_user_message(
        "open YouTube",
        assistant,
        router,
        executor,
    )

    output = capsys.readouterr().out

    assert browser.opened_urls == [
        ("https://www.youtube.com", 2)
    ]
    assert "browser could not open the website" in output.lower()
    assert assistant.received_messages == []
    
def test_recognized_application_request_uses_executor(capsys):
    assistant = FakeAssistant()
    executor = FakeExecutor()
    router = create_router()

    process_user_message(
        "launch calculator",
        assistant,
        router,
        executor,
    )

    output = capsys.readouterr().out

    assert len(executor.received_requests) == 1
    assert executor.received_requests[0].action == "application.open"
    assert executor.received_requests[0].parameters["app_id"] == (
        "calculator"
    )
    assert assistant.received_messages == []
    assert "Action completed successfully." in output


def test_unknown_request_goes_to_ai_assistant(capsys):
    assistant = FakeAssistant()
    executor = FakeExecutor()
    router = create_router()

    process_user_message(
        "Explain Python decorators",
        assistant,
        router,
        executor,
    )

    output = capsys.readouterr().out

    assert assistant.received_messages == [
        "Explain Python decorators"
    ]
    assert executor.received_requests == []
    assert "AI response" in output


def test_google_website_request_uses_executor(capsys):
    assistant = FakeAssistant()
    executor = FakeExecutor()
    router = create_router()

    process_user_message(
        "please open Google",
        assistant,
        router,
        executor,
    )

    output = capsys.readouterr().out

    assert len(executor.received_requests) == 1
    assert executor.received_requests[0].action == "website.open"
    assert "Action completed successfully." in output
    assert assistant.received_messages == []


def test_executor_failure_is_displayed(capsys):
    class FailingExecutor:
        def execute(self, request):
            return ActionResult(
                success=False,
                message="The requested action could not be completed.",
            )

    assistant = FakeAssistant()
    router = create_router()

    process_user_message(
        "open YouTube",
        assistant,
        router,
        FailingExecutor(),
    )

    output = capsys.readouterr().out

    assert "could not be completed" in output
    assert assistant.received_messages == []