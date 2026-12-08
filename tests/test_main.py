
from app import main


class FakeQtApplication:
    def __init__(self, args):
        self.args = args
        self.application_name = None

    def setApplicationName(self, name):
        self.application_name = name

    def exec(self):
        return 0


class FakeFridayApplication:
    def __init__(self):
        self.health_monitor = object()
        self.services = object()
        self.shutdown_called = False

    def start(self):
        return {"health": {"status": "healthy"}}

    def shutdown(self):
        self.shutdown_called = True


class FakeMainWindow:
    def __init__(self, health_monitor, services):
        self.health_monitor = health_monitor
        self.services = services
        self.shown = False

    def show(self):
        self.shown = True


def test_main_success(monkeypatch, capsys):
    fake_qt = FakeQtApplication
    fake_application = FakeFridayApplication()
    created_windows = []

    monkeypatch.setattr(main, "QApplication", fake_qt)
    monkeypatch.setattr(
        main,
        "FridayApplication",
        lambda: fake_application,
    )
    monkeypatch.setattr(
        main,
        "FridayMainWindow",
        lambda health_monitor, services: (
            created_windows.append(
                FakeMainWindow(health_monitor, services)
            )
            or created_windows[-1]
        ),
    )

    result = main.main()

    assert result == 0
    assert fake_application.shutdown_called is True
    assert created_windows[0].shown is True
    assert fake_qt.__name__ == "FakeQtApplication"
    assert "FRIDAY started successfully: healthy" in capsys.readouterr().out


def test_main_startup_exception(monkeypatch, capsys):
    fake_application = FakeFridayApplication()

    def failing_start():
        raise RuntimeError("Startup failed")

    fake_application.start = failing_start

    monkeypatch.setattr(
        main,
        "QApplication",
        FakeQtApplication,
    )
    monkeypatch.setattr(
        main,
        "FridayApplication",
        lambda: fake_application,
    )
    monkeypatch.setattr(
        main,
        "handle_exception",
        lambda error, context: "Safe startup error",
    )

    result = main.main()

    assert result == 1
    assert fake_application.shutdown_called is True
    assert "Safe startup error" in capsys.readouterr().out


def test_main_window_exception(monkeypatch):
    fake_application = FakeFridayApplication()

    monkeypatch.setattr(
        main,
        "QApplication",
        FakeQtApplication,
    )
    monkeypatch.setattr(
        main,
        "FridayApplication",
        lambda: fake_application,
    )

    def failing_window(**kwargs):
        raise RuntimeError("Window creation failed")

    monkeypatch.setattr(
        main,
        "FridayMainWindow",
        failing_window,
    )
    monkeypatch.setattr(
        main,
        "handle_exception",
        lambda error, context: "Window error handled",
    )

    result = main.main()

    assert result == 1
    assert fake_application.shutdown_called is True
