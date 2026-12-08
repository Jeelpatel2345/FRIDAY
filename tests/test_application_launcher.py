from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from types import SimpleNamespace
from typing import Any

import pytest
from pathlib import Path

from app.automation.application_discovery import (
    DiscoveredApplication,
    WindowsApplicationDiscovery,
)
from app.automation.application_index import ApplicationIndex
from app.automation.application_launcher import ApplicationLauncher
from app.automation.application_registry import (
    ApplicationDefinition,
    ApplicationRegistry,
)
from app.automation.application_resolver import ApplicationResolver
from app.automation.default_applications import (
    create_default_application_registry,
)
from app.automation.models import ActionRequest
from app.automation.setup import create_command_executor
class FakeProcess:
    """Fake process used to prevent real application launches."""
import sys

def make_registry() -> ApplicationRegistry:
    registry = ApplicationRegistry()

    registry.register(
        ApplicationDefinition(
            app_id="test_editor",
            display_name="Test Editor",
            aliases=("editor", "my editor"),
            executable_hint="test-editor.exe",
        )
    )

    return registry

def test_discover_windows_start_menu_applications(tmp_path):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "Google Chrome.lnk").write_text(
        "fake shortcut",
        encoding="utf-8",
    )
    (start_menu / "Spotify.lnk").write_text(
        "fake shortcut",
        encoding="utf-8",
    )

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    applications = discovery.discover()

    names = {application.display_name for application in applications}

    assert names == {"Google Chrome", "Spotify"}
def test_registry_reader_handles_root_access_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[object, ...]] = []

    def failing_open_key(*args: object) -> None:
        calls.append(args)
        raise OSError("Registry access denied")

    fake_winreg = SimpleNamespace(
        HKEY_LOCAL_MACHINE=1,
        HKEY_CURRENT_USER=2,
        KEY_READ=0x20019,
        KEY_WOW64_64KEY=0x0100,
        KEY_WOW64_32KEY=0x0200,
        OpenKey=failing_open_key,
    )

    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    discovery = WindowsApplicationDiscovery()

    assert discovery._read_windows_registry_entries() == ()
    assert len(calls) == 4

def test_registry_reader_skips_inaccessible_application_subkeys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeRegistryKey:
        def __enter__(self) -> "FakeRegistryKey":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    root_key = FakeRegistryKey()
    subkey_attempts: list[str] = []

    def fake_open_key(*args: object) -> FakeRegistryKey:
        if len(args) == 4:
            return root_key

        subkey_attempts.append(str(args[1]))
        raise OSError("Application subkey access denied")

    def fake_enum_key(key: object, index: int) -> str:
        if index == 0:
            return "InaccessibleApplication"

        raise OSError("No more registry entries")

    fake_winreg = SimpleNamespace(
        HKEY_LOCAL_MACHINE=1,
        HKEY_CURRENT_USER=2,
        KEY_READ=0x20019,
        KEY_WOW64_64KEY=0x0100,
        KEY_WOW64_32KEY=0x0200,
        OpenKey=fake_open_key,
        EnumKey=fake_enum_key,
    )

    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    discovery = WindowsApplicationDiscovery()

    assert discovery._read_windows_registry_entries() == ()
    assert subkey_attempts == ["InaccessibleApplication"] * 4
    
def test_registry_reader_skips_entries_without_display_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeRegistryKey:
        def __enter__(self) -> "FakeRegistryKey":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    root_key = FakeRegistryKey()
    application_key = FakeRegistryKey()

    def fake_open_key(*args: object) -> FakeRegistryKey:
        if len(args) == 4:
            return root_key

        return application_key

    def fake_enum_key(key: object, index: int) -> str:
        if index == 0:
            return "ApplicationWithoutDisplayName"

        raise OSError("No more registry entries")

    def fake_query_value_ex(
        key: object,
        value_name: str,
    ) -> tuple[object, int]:
        raise OSError(f"{value_name} is unavailable")

    fake_winreg = SimpleNamespace(
        HKEY_LOCAL_MACHINE=1,
        HKEY_CURRENT_USER=2,
        KEY_READ=0x20019,
        KEY_WOW64_64KEY=0x0100,
        KEY_WOW64_32KEY=0x0200,
        OpenKey=fake_open_key,
        EnumKey=fake_enum_key,
        QueryValueEx=fake_query_value_ex,
    )

    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    discovery = WindowsApplicationDiscovery()

    assert discovery._read_windows_registry_entries() == ()
    
def test_registry_reader_skips_non_string_display_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeRegistryKey:
        def __enter__(self) -> "FakeRegistryKey":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    root_key = FakeRegistryKey()
    application_key = FakeRegistryKey()

    def fake_open_key(*args: object) -> FakeRegistryKey:
        if len(args) == 4:
            return root_key

        return application_key

    def fake_enum_key(key: object, index: int) -> str:
        if index == 0:
            return "ApplicationWithInvalidDisplayName"

        raise OSError("No more registry entries")

    def fake_query_value_ex(
        key: object,
        value_name: str,
    ) -> tuple[object, int]:
        if value_name == "DisplayName":
            return 12345, 0

        raise OSError(f"{value_name} is unavailable")

    fake_winreg = SimpleNamespace(
        HKEY_LOCAL_MACHINE=1,
        HKEY_CURRENT_USER=2,
        KEY_READ=0x20019,
        KEY_WOW64_64KEY=0x0100,
        KEY_WOW64_32KEY=0x0200,
        OpenKey=fake_open_key,
        EnumKey=fake_enum_key,
        QueryValueEx=fake_query_value_ex,
    )

    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    discovery = WindowsApplicationDiscovery()

    assert discovery._read_windows_registry_entries() == ()
    
def test_registry_reader_skips_whitespace_only_display_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeRegistryKey:
        def __enter__(self) -> "FakeRegistryKey":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    root_key = FakeRegistryKey()
    application_key = FakeRegistryKey()

    def fake_open_key(*args: object) -> FakeRegistryKey:
        if len(args) == 4:
            return root_key

        return application_key

    def fake_enum_key(key: object, index: int) -> str:
        if index == 0:
            return "ApplicationWithBlankDisplayName"

        raise OSError("No more registry entries")

    def fake_query_value_ex(
        key: object,
        value_name: str,
    ) -> tuple[object, int]:
        if value_name == "DisplayName":
            return "   ", 0

        raise OSError(f"{value_name} is unavailable")

    fake_winreg = SimpleNamespace(
        HKEY_LOCAL_MACHINE=1,
        HKEY_CURRENT_USER=2,
        KEY_READ=0x20019,
        KEY_WOW64_64KEY=0x0100,
        KEY_WOW64_32KEY=0x0200,
        OpenKey=fake_open_key,
        EnumKey=fake_enum_key,
        QueryValueEx=fake_query_value_ex,
    )

    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    discovery = WindowsApplicationDiscovery()

    assert discovery._read_windows_registry_entries() == ()
    
def test_registry_discovery_handles_non_string_display_icon() -> None:
    discovery = WindowsApplicationDiscovery(
        registry_provider=lambda: (
            {
                "display_name": "Test Application",
                "display_icon": 12345,
            },
        ),
    )

    applications = discovery._discover_registry_applications()

    assert len(applications) == 1
    assert applications[0].display_name == "Test Application"
    assert applications[0].executable_path is None
    assert applications[0].launch_type == "registry"
    
def test_registry_reader_handles_missing_optional_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeRegistryKey:
        def __enter__(self) -> "FakeRegistryKey":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    root_key = FakeRegistryKey()
    application_key = FakeRegistryKey()

    def fake_open_key(*args: object) -> FakeRegistryKey:
        if len(args) == 4:
            return root_key

        return application_key

    def fake_enum_key(key: object, index: int) -> str:
        if index == 0:
            return "TestApplication"

        raise OSError("No more registry entries")

    def fake_query_value_ex(
        key: object,
        value_name: str,
    ) -> tuple[object, int]:
        if value_name == "DisplayName":
            return "Test Application", 1

        raise OSError(f"{value_name} is unavailable")

    fake_winreg = SimpleNamespace(
        HKEY_LOCAL_MACHINE=1,
        HKEY_CURRENT_USER=2,
        KEY_READ=0x20019,
        KEY_WOW64_64KEY=0x0100,
        KEY_WOW64_32KEY=0x0200,
        OpenKey=fake_open_key,
        EnumKey=fake_enum_key,
        QueryValueEx=fake_query_value_ex,
    )

    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    discovery = WindowsApplicationDiscovery()

    entries = discovery._read_windows_registry_entries()

    assert len(entries) == 4
    assert all(
        entry["display_name"] == "Test Application"
        for entry in entries
    )
    assert all(entry["display_icon"] is None for entry in entries)
    
def test_registry_reader_handles_unavailable_winreg(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "winreg", None)

    discovery = WindowsApplicationDiscovery()

    assert discovery._read_windows_registry_entries() == ()
    
def test_extract_executable_path_rejects_unclosed_quote() -> None:
    result = WindowsApplicationDiscovery._extract_executable_path(
        '"C:\\Program Files\\BrokenApp\\broken.exe,0'
    )

    assert result is None
    
def test_extract_executable_path_rejects_empty_quoted_path() -> None:
    result = WindowsApplicationDiscovery._extract_executable_path('""')

    assert result is None
    
@pytest.mark.parametrize(
    ("excluded_value", "excluded_setting"),
    [
        ("SystemComponent", 1),
        ("NoDisplay", 1),
        ("ParentKeyName", "ParentApplication"),
        ("ReleaseType", "Update"),
    ],
)
def test_registry_reader_excludes_non_user_facing_entries(
    monkeypatch,
    excluded_value,
    excluded_setting,
) -> None:
    from types import SimpleNamespace
    import sys

    class FakeRegistryKey:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class FakeWinreg:
        HKEY_LOCAL_MACHINE = object()
        HKEY_CURRENT_USER = object()
        KEY_WOW64_64KEY = 0x0100
        KEY_WOW64_32KEY = 0x0200
        KEY_READ = 0x20019

        def OpenKey(self, *args):
            return FakeRegistryKey()

        def EnumKey(self, key, index):
            if index == 0:
                return "TestApplication"
            raise OSError

        def QueryValueEx(self, key, name):
            values = {
                "DisplayName": "Test Application",
                excluded_value: excluded_setting,
            }

            if name not in values:
                raise OSError

            return values[name], 0

    monkeypatch.setitem(sys.modules, "winreg", FakeWinreg())

    discovery = WindowsApplicationDiscovery()

    entries = discovery._read_windows_registry_entries()

    assert entries == ()    
    
def test_extract_executable_path_rejects_whitespace_display_icon() -> None:
    result = WindowsApplicationDiscovery._extract_executable_path("   ")

    assert result is None
    
def test_extract_executable_path_handles_resolve_os_error(
    tmp_path,
    monkeypatch,
) -> None:
    executable = tmp_path / "sample.exe"
    executable.touch()

    def raise_os_error(self, *args, **kwargs):
        raise OSError("Simulated path resolution failure")

    monkeypatch.setattr(Path, "resolve", raise_os_error)

    result = WindowsApplicationDiscovery._extract_executable_path(
        str(executable)
    )

    assert result is None
    
def test_start_menu_directories_use_windows_environment_variables(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    appdata = tmp_path / "UserData"
    programdata = tmp_path / "SystemData"

    monkeypatch.setenv("APPDATA", str(appdata))
    monkeypatch.setenv("PROGRAMDATA", str(programdata))

    discovery = WindowsApplicationDiscovery()

    directories = discovery._get_start_menu_directories()

    assert directories == (
        appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        programdata / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    )
    
def test_resolver_handles_concurrent_refresh_requests(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "Spotify.lnk").write_text("shortcut")

    class CountingDiscovery:
        def __init__(self):
            self.calls = 0
            self.lock = Lock()

        def discover(self):
            with self.lock:
                self.calls += 1

            return WindowsApplicationDiscovery(
                start_menu_directories=[start_menu],
            ).discover()

    discovery = CountingDiscovery()
    index = ApplicationIndex(discovery)

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        index,
    )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(
            executor.map(
                lambda _: resolver.refresh_if_stale(),
                range(20),
            )
        )

    assert all(result == 1 for result in results)
    assert discovery.calls == 1

def test_resolver_concurrent_lookups_return_discovered_app(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "Spotify.lnk").write_text("shortcut")

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        ApplicationIndex(
            WindowsApplicationDiscovery(
                start_menu_directories=[start_menu],
            )
        ),
    )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(
            executor.map(
                lambda _: resolver.resolve("Spotify"),
                range(20),
            )
        )

    assert all(result is not None for result in results)
    assert all(
        result.display_name == "Spotify"
        for result in results
    )

def test_application_index_refreshes_discovered_applications(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "Spotify.lnk").write_text("shortcut")
    (start_menu / "Android Studio.lnk").write_text("shortcut")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    count = index.refresh()

    assert count == 2
    assert len(index.list_applications()) == 2

def test_resolver_finds_manually_registered_application(tmp_path):
    registry = make_registry()

    index = ApplicationIndex(
        WindowsApplicationDiscovery(
            start_menu_directories=[tmp_path],
        )
    )

    resolver = ApplicationResolver(registry, index)

    application = resolver.resolve("editor")

    assert application is not None
    assert isinstance(application, ApplicationDefinition)
    assert application.app_id == "test_editor"

def test_resolver_finds_automatically_discovered_application(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "Spotify.lnk").write_text("shortcut")

    registry = ApplicationRegistry()
    index = ApplicationIndex(
        WindowsApplicationDiscovery(
            start_menu_directories=[start_menu],
        )
    )

    resolver = ApplicationResolver(registry, index)
    resolver.refresh()

    application = resolver.resolve("Spotify")

    assert application is not None
    assert isinstance(application, DiscoveredApplication)
    assert application.display_name == "Spotify"

def test_resolver_prioritizes_manual_registry(tmp_path):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "Test Editor.lnk").write_text("shortcut")

    registry = make_registry()
    index = ApplicationIndex(
        WindowsApplicationDiscovery(
            start_menu_directories=[start_menu],
        )
    )

    resolver = ApplicationResolver(registry, index)
    resolver.refresh()

    application = resolver.resolve("Test Editor")

    assert isinstance(application, ApplicationDefinition)
    assert application.app_id == "test_editor"

def test_resolver_finds_manual_application_when_discovery_fails(
    tmp_path,
    monkeypatch,
):
    registry = make_registry()

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
    )

    index = ApplicationIndex(discovery)

    def failing_discovery():
        raise OSError("Discovery unavailable")

    monkeypatch.setattr(
        discovery,
        "discover",
        failing_discovery,
    )

    resolver = ApplicationResolver(registry, index)

    # Manual registry resolution must not require discovery.
    application = resolver.resolve("editor")

    assert application is not None
    assert isinstance(application, ApplicationDefinition)
    assert application.app_id == "test_editor"
@pytest.mark.parametrize(
    "invalid_name",
    [
        "",
        "   ",
        None,
        123,
    ],
)
def test_resolver_rejects_invalid_names_without_discovery(
    tmp_path,
    monkeypatch,
    invalid_name,
):
    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
    )

    discovery_calls = []

    def track_discovery():
        discovery_calls.append(True)
        return ()

    monkeypatch.setattr(
        discovery,
        "discover",
        track_discovery,
    )

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        ApplicationIndex(discovery),
    )

    result = resolver.resolve(invalid_name)

    assert result is None
    assert discovery_calls == []

def test_resolver_returns_none_for_unknown_application(tmp_path):
    resolver = ApplicationResolver(
        ApplicationRegistry(),
        ApplicationIndex(
            WindowsApplicationDiscovery(
                start_menu_directories=[tmp_path],
            )
        ),
    )

    resolver.refresh()

    assert resolver.resolve("Unknown Application") is None

def test_resolver_normalizes_manual_application_names():
    registry = ApplicationRegistry()

    registry.register(
        ApplicationDefinition(
            app_id="visual_studio_code",
            display_name="Visual Studio Code",
            aliases=("vs code",),
            executable_hint="code.exe",
        )
    )

    resolver = ApplicationResolver(
        registry,
        ApplicationIndex(
            WindowsApplicationDiscovery(
                start_menu_directories=[],
            )
        ),
    )

    application = resolver.resolve(
        "  VISUAL   STUDIO   CODE  "
    )

    assert application is not None
    assert application.display_name == "Visual Studio Code"

def test_resolver_normalizes_manual_application_aliases():
    registry = ApplicationRegistry()

    registry.register(
        ApplicationDefinition(
            app_id="visual_studio_code",
            display_name="Visual Studio Code",
            aliases=("vs code",),
            executable_hint="code.exe",
        )
    )

    resolver = ApplicationResolver(
        registry,
        ApplicationIndex(
            WindowsApplicationDiscovery(
                start_menu_directories=[],
            )
        ),
    )

    application = resolver.resolve(
        "  VS   CODE  "
    )

    assert application is not None
    assert application.display_name == "Visual Studio Code"

def test_resolver_automatically_refreshes_after_interval(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    spotify = start_menu / "Spotify.lnk"

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    current_time = [100.0]

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        index,
        refresh_interval_seconds=300,
        clock=lambda: current_time[0],
    )

    # First lookup initializes the index.
    assert resolver.resolve("Spotify") is None

    # Add an application after the initial refresh.
    spotify.write_text("shortcut")

    # It should not refresh before the interval expires.
    current_time[0] = 200.0
    assert resolver.resolve("Spotify") is None

    # It should still not refresh just before the boundary.
    current_time[0] = 399.999
    assert resolver.resolve("Spotify") is None

    # Exactly 300 seconds have elapsed.
    current_time[0] = 400.0

    application = resolver.resolve("Spotify")

    assert application is not None
    assert application.display_name == "Spotify"

def test_manual_application_takes_priority_over_discovered_application(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "Test Editor.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    registry = ApplicationRegistry()

    registry.register(
        ApplicationDefinition(
            app_id="test_editor",
            display_name="Test Editor",
            aliases=("editor",),
            executable_hint="test-editor.exe",
        )
    )

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    resolver = ApplicationResolver(
        registry,
        ApplicationIndex(discovery),
    )

    application = resolver.resolve("Test Editor")

    assert application is not None
    assert not isinstance(application, DiscoveredApplication)
    assert application.display_name == "Test Editor"

def test_manual_application_alias_takes_priority_over_discovered_application(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "VS Code.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    registry = ApplicationRegistry()

    registry.register(
        ApplicationDefinition(
            app_id="visual_studio_code",
            display_name="Visual Studio Code",
            aliases=("vs code",),
            executable_hint="code.exe",
        )
    )

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    index = ApplicationIndex(discovery)

    resolver = ApplicationResolver(
        registry,
        index,
    )

    application = resolver.resolve("VS Code")

    assert application is not None
    assert isinstance(application, ApplicationDefinition)
    assert application.app_id == "visual_studio_code"

    assert index.list_applications() == ()

def test_manual_alias_collision_is_rejected_without_modifying_registry():
    registry = ApplicationRegistry()

    first_application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("editor",),
        executable_hint="code.exe",
    )

    second_application = ApplicationDefinition(
        app_id="sublime_text",
        display_name="Sublime Text",
        aliases=("  EDITOR  ",),
        executable_hint="sublime_text.exe",
    )

    registry.register(first_application)

    with pytest.raises(ValueError, match="already registered"):
        registry.register(second_application)

    assert registry.resolve("editor") == first_application
    assert registry.get("sublime_text") is None
    assert registry.list_applications() == (first_application,)

def test_manual_alias_cannot_collide_with_existing_display_name():
    registry = ApplicationRegistry()

    first_application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("code editor",),
        executable_hint="code.exe",
    )

    second_application = ApplicationDefinition(
        app_id="sublime_text",
        display_name="Sublime Text",
        aliases=("  VISUAL STUDIO CODE  ",),
        executable_hint="sublime_text.exe",
    )

    registry.register(first_application)

    with pytest.raises(ValueError, match="already registered"):
        registry.register(second_application)

    assert registry.resolve("visual studio code") == first_application
    assert registry.get("sublime_text") is None
    assert registry.list_applications() == (first_application,)

def test_manual_display_name_cannot_collide_with_existing_alias():
    registry = ApplicationRegistry()

    first_application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("code editor",),
        executable_hint="code.exe",
    )

    second_application = ApplicationDefinition(
        app_id="sublime_text",
        display_name="  CODE EDITOR  ",
        aliases=("sublime",),
        executable_hint="sublime_text.exe",
    )

    registry.register(first_application)

    with pytest.raises(ValueError, match="already registered"):
        registry.register(second_application)

    assert registry.resolve("code editor") == first_application
    assert registry.get("sublime_text") is None
    assert registry.list_applications() == (first_application,)

def test_resolver_refreshes_on_every_lookup_when_interval_is_zero(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    current_time = [100.0]

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        index,
        refresh_interval_seconds=0,
        clock=lambda: current_time[0],
    )

    # First lookup initializes the index.
    assert resolver.resolve("Spotify") is None

    # Add the application without advancing the clock.
    spotify = start_menu / "Spotify.lnk"
    spotify.write_text("shortcut")

    # Zero interval should allow an immediate refresh.
    application = resolver.resolve("Spotify")

    assert application is not None
    assert application.display_name == "Spotify"

def test_resolver_does_not_refresh_prematurely_when_clock_moves_backwards(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    current_time = [100.0]

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        index,
        refresh_interval_seconds=300,
        clock=lambda: current_time[0],
    )

    # Initial refresh.
    assert resolver.resolve("Spotify") is None

    # Add an application after the initial refresh.
    (start_menu / "Spotify.lnk").write_text("shortcut")

    # Move the clock backwards.
    current_time[0] = 50.0
    assert resolver.resolve("Spotify") is None

    # The elapsed interval has still not reached 300 seconds.
    current_time[0] = 399.0
    assert resolver.resolve("Spotify") is None

    # At exactly 300 seconds from the initial timestamp, refresh.
    current_time[0] = 400.0

    application = resolver.resolve("Spotify")

    assert application is not None
    assert application.display_name == "Spotify"

def test_resolver_retries_after_failed_refresh(
    tmp_path,
    monkeypatch,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    original_refresh = index.refresh
    refresh_calls = 0

    def flaky_refresh():
        nonlocal refresh_calls
        refresh_calls += 1

        if refresh_calls == 1:
            raise OSError("Temporary discovery failure")

        return original_refresh()

    monkeypatch.setattr(index, "refresh", flaky_refresh)

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        index,
        refresh_interval_seconds=300,
        clock=lambda: 100.0,
    )

    # First refresh fails and propagates the exception.
    with pytest.raises(OSError, match="Temporary discovery failure"):
        resolver.resolve("Spotify")

    # Add the application before the retry.
    (start_menu / "Spotify.lnk").write_text("shortcut")

    # The next lookup should retry immediately and succeed.
    application = resolver.resolve("Spotify")

    assert application is not None
    assert application.display_name == "Spotify"
    assert refresh_calls == 2

def test_resolver_force_refresh_resets_automatic_refresh_timer(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    current_time = [100.0]

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        index,
        refresh_interval_seconds=300,
        clock=lambda: current_time[0],
    )

    # Initial refresh at time 100.
    assert resolver.resolve("Spotify") is None

    # Force refresh at time 200.
    current_time[0] = 200.0
    resolver.refresh()

    # Add another application after the forced refresh.
    (start_menu / "Discord.lnk").write_text("shortcut")

    # Only 299 seconds have elapsed since forced refresh.
    current_time[0] = 499.0
    assert resolver.resolve("Discord") is None

    # Exactly 300 seconds have elapsed since forced refresh.
    current_time[0] = 500.0

    application = resolver.resolve("Discord")

    assert application is not None
    assert application.display_name == "Discord"

def test_application_index_preserves_catalogue_after_failed_refresh(
    tmp_path,
    monkeypatch,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    spotify = start_menu / "Spotify.lnk"
    spotify.write_text("shortcut")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    # Build the initial catalogue.
    assert index.refresh() == 1

    original_application = index.resolve("Spotify")
    assert original_application is not None

    def failing_discovery():
        raise OSError("Temporary discovery failure")

    monkeypatch.setattr(
        discovery,
        "discover",
        failing_discovery,
    )

    # Failed refresh should propagate the exception.
    with pytest.raises(OSError, match="Temporary discovery failure"):
        index.refresh()

    # The previous catalogue must remain available.
    assert index.resolve("Spotify") == original_application
    assert len(index.list_applications()) == 1

def test_application_index_clears_stale_entries_after_empty_refresh(
    tmp_path,
    monkeypatch,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    spotify = start_menu / "Spotify.lnk"
    spotify.write_text("shortcut")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    # Initial discovery finds Spotify.
    assert index.refresh() == 1
    assert index.resolve("Spotify") is not None

    # Discovery succeeds but finds no applications.
    monkeypatch.setattr(
        discovery,
        "discover",
        lambda: (),
    )

    assert index.refresh() == 0

    # The stale application must no longer be available.
    assert index.resolve("Spotify") is None
    assert index.list_applications() == ()


def test_application_index_resolves_names_with_case_and_whitespace(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "Visual Studio Code.lnk").write_text("shortcut")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    assert index.refresh() == 1

    application = index.resolve("  visual   studio   code  ")

    assert application is not None
    assert application.display_name == "Visual Studio Code"

def test_application_index_deduplicates_normalized_names(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "Visual Studio Code.lnk").write_text("shortcut")
    (start_menu / "Visual   Studio Code.lnk").write_text("shortcut")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    # Both names normalize to the same index key.
    assert index.refresh() == 1

    application = index.resolve("visual studio code")

    assert application is not None
    assert application.display_name.strip() != ""
    assert len(index.list_applications()) == 1

def test_application_index_clear_removes_all_entries_and_allows_refresh(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    spotify = start_menu / "Spotify.lnk"
    spotify.write_text("shortcut")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    assert index.refresh() == 1
    assert index.resolve("Spotify") is not None

    # Clear the index.
    index.clear()

    assert index.resolve("Spotify") is None
    assert index.list_applications() == ()

    # Refresh should rebuild the catalogue.
    assert index.refresh() == 1
    assert index.resolve("Spotify") is not None

def test_resolver_force_refresh_updates_catalogue(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    index = ApplicationIndex(
        WindowsApplicationDiscovery(
            start_menu_directories=[start_menu],
        )
    )

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        index,
    )

    assert resolver.refresh() == 0

    (start_menu / "Spotify.lnk").write_text("shortcut")

    count = resolver.refresh()

    assert count == 1
    assert resolver.resolve("Spotify") is not None

def test_resolver_does_not_refresh_for_registered_application(
    tmp_path,
):
    registry = make_registry()

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
    )
    index = ApplicationIndex(discovery)

    current_time = [100.0]
    resolver = ApplicationResolver(
        registry,
        index,
        clock=lambda: current_time[0],
    )

    # Resolve the manually registered application.
    application = resolver.resolve("editor")

    assert application is not None
    assert isinstance(application, ApplicationDefinition)

    # The automatic index has not been refreshed.
    assert index.list_applications() == ()

@pytest.mark.parametrize(
    "invalid_interval",
    [
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        False,
    ],
)
def test_resolver_rejects_invalid_refresh_interval(
    tmp_path,
    invalid_interval,
):
    index = ApplicationIndex(
        WindowsApplicationDiscovery(
            start_menu_directories=[tmp_path],
        )
    )

    with pytest.raises(ValueError):
        ApplicationResolver(
            ApplicationRegistry(),
            index,
            refresh_interval_seconds=invalid_interval,
        )

@pytest.mark.parametrize(
    "valid_interval",
    [
        0,
        0.5,
        300,
    ],
)
def test_resolver_accepts_valid_refresh_intervals(
    tmp_path,
    valid_interval,
):
    index = ApplicationIndex(
        WindowsApplicationDiscovery(
            start_menu_directories=[tmp_path],
        )
    )

    resolver = ApplicationResolver(
        ApplicationRegistry(),
        index,
        refresh_interval_seconds=valid_interval,
    )

    assert resolver is not None

def test_application_index_returns_none_for_unknown_application(
    tmp_path,
):
    index = ApplicationIndex(
        WindowsApplicationDiscovery(
            start_menu_directories=[tmp_path],
        )
    )
    index.refresh()

    assert index.resolve("Unknown Application") is None

def test_application_index_refresh_replaces_old_entries(tmp_path):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    spotify = start_menu / "Spotify.lnk"
    spotify.write_text("shortcut")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    index.refresh()
    assert index.resolve("Spotify") is not None

    spotify.unlink()
    index.refresh()

    assert index.resolve("Spotify") is None

def test_discover_windows_applications_recursively(tmp_path):
    start_menu = tmp_path / "StartMenu"
    folder = start_menu / "Development"
    folder.mkdir(parents=True)

    shortcut = folder / "Android Studio.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    applications = discovery.discover()

    assert len(applications) == 1
    assert applications[0].display_name == "Android Studio"
    assert applications[0].shortcut_path == shortcut.resolve()

def test_discover_windows_applications_ignores_non_shortcuts(tmp_path):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "Spotify.lnk").write_text("shortcut")
    (start_menu / "notes.txt").write_text("not an application")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    applications = discovery.discover()

    assert len(applications) == 1
    assert applications[0].display_name == "Spotify"


def test_discover_windows_applications_removes_duplicate_names(tmp_path):
    first = tmp_path / "First"
    second = tmp_path / "Second"

    first.mkdir()
    second.mkdir()

    (first / "Spotify.lnk").write_text("shortcut")
    (second / "spotify.lnk").write_text("shortcut")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[first, second],
    )

    applications = discovery.discover()

    assert len(applications) == 1


def test_discover_windows_applications_empty_directory(tmp_path):
    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
    )

    assert discovery.discover() == ()


def test_discovered_application_is_immutable(tmp_path):
    application = DiscoveredApplication(
        display_name="Spotify",
        shortcut_path=tmp_path / "Spotify.lnk",
    )

    with pytest.raises(AttributeError):
        application.display_name = "Chrome"

def test_launch_registered_application() -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []

    def fake_popen(
        command: list[str],
        **kwargs: Any,
    ) -> FakeProcess:
        calls.append((command, kwargs))
        return FakeProcess()

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: r"C:\Apps\test-editor.exe",
        popen=fake_popen,
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is True
    assert result.message == "Opening Test Editor."
    assert calls[0][0] == [r"C:\Apps\test-editor.exe"]
    assert calls[0][1]["shell"] is False


def test_launch_using_registered_alias() -> None:
    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: r"C:\Apps\test-editor.exe",
        popen=lambda *args, **kwargs: FakeProcess(),
    )

    result = launcher.open_application({"app_id": "editor"})

    assert result.success is True


def test_launch_using_alias_with_spaces() -> None:
    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: r"C:\Apps\test-editor.exe",
        popen=lambda *args, **kwargs: FakeProcess(),
    )

    result = launcher.open_application({"app_id": "my editor"})

    assert result.success is True


def test_reject_unregistered_application() -> None:
    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: r"C:\Apps\anything.exe",
        popen=lambda *args, **kwargs: FakeProcess(),
    )

    result = launcher.open_application({"app_id": "unknown_app"})

    assert result.success is False
    assert "Website fallback is unavailable" in result.message

def test_reject_missing_application_id() -> None:
    launcher = ApplicationLauncher(make_registry())

    result = launcher.open_application({})

    assert result.success is False
    assert "provide an application" in result.message


def test_reject_non_string_application_id() -> None:
    launcher = ApplicationLauncher(make_registry())

    result = launcher.open_application({"app_id": 123})

    assert result.success is False


def test_report_application_not_installed() -> None:
    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        popen=lambda *args, **kwargs: FakeProcess(),
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is False
    assert "not found" in result.message


def test_report_launch_os_error() -> None:
    def failing_popen(*args: Any, **kwargs: Any) -> None:
        raise OSError("Permission denied")

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: r"C:\Apps\test-editor.exe",
        popen=failing_popen,
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is False
    assert "Permission denied" in result.message


def test_launcher_never_uses_shell() -> None:
    captured: dict[str, Any] = {}

    def fake_popen(
        command: list[str],
        **kwargs: Any,
    ) -> FakeProcess:
        captured.update(kwargs)
        return FakeProcess()

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: r"C:\Apps\test-editor.exe",
        popen=fake_popen,
    )

    launcher.open_application({"app_id": "test_editor"})

    assert captured["shell"] is False


def test_default_registry_contains_expected_apps() -> None:
    registry = create_default_application_registry()

    assert registry.resolve("chrome") is not None
    assert registry.resolve("vscode") is not None
    assert registry.resolve("calculator") is not None
    assert registry.resolve("notepad") is not None


def test_windows_discovers_executable_in_installation_directory(
    tmp_path: Any,
) -> None:
    app_directory = tmp_path / "Programs"
    app_directory.mkdir()

    executable = app_directory / "test-editor.exe"
    executable.write_text("fake executable", encoding="utf-8")

    calls: list[tuple[list[str], dict[str, Any]]] = []

    def fake_popen(
        command: list[str],
        **kwargs: Any,
    ) -> FakeProcess:
        calls.append((command, kwargs))
        return FakeProcess()

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        popen=fake_popen,
        platform_name="Windows",
        search_directories=[app_directory],
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is True
    assert result.data["launch_type"] == "executable"
    assert calls[0][0] == [str(executable.resolve())]
    assert calls[0][1]["shell"] is False


def test_windows_discovers_start_menu_shortcut(
    tmp_path: Any,
) -> None:
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "Test Editor.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    opened: list[str] = []

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        startfile=lambda path: opened.append(path),
        platform_name="Windows",
        search_directories=[],
        start_menu_directories=[start_menu],
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is True
    assert result.data["launch_type"] == "shortcut"
    assert opened == [str(shortcut.resolve())]


def test_windows_reports_missing_shortcut_opener(
    tmp_path: Any,
) -> None:
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "Test Editor.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,

        # Explicitly disable the real Windows shortcut opener.
        startfile=None,

        platform_name="Windows",
        search_directories=[],
        start_menu_directories=[start_menu],
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is False
    assert "shortcut launching is unavailable" in result.message


def test_windows_does_not_launch_unregistered_application(
    tmp_path: Any,
) -> None:
    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: r"C:\Apps\anything.exe",
        platform_name="Windows",
        search_directories=[tmp_path],
        start_menu_directories=[tmp_path],
    )

    result = launcher.open_application({"app_id": "unknown_app"})

    assert result.success is False
    assert "Website fallback is unavailable" in result.message

def test_windows_discovers_application_from_app_paths_registry(
    tmp_path,
) -> None:
    executable = tmp_path / "test-editor.exe"
    executable.write_text("fake executable")

    registry_calls = []
    launch_calls = []

    def fake_registry_lookup(name: str) -> str | None:
        registry_calls.append(name)
        return str(executable)

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        popen=lambda command, **kwargs: launch_calls.append(
            (command, kwargs)
        ),
        platform_name="Windows",
        search_directories=[],
        start_menu_directories=[],
        app_paths_lookup=fake_registry_lookup,
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is True
    assert result.data["launch_type"] == "registry"
    assert result.data["executable"] == str(executable.resolve())
    assert registry_calls == ["test-editor.exe"]
    assert launch_calls[0][0] == [str(executable.resolve())]
    assert launch_calls[0][1]["shell"] is False


def test_windows_registry_lookup_is_skipped_when_not_windows() -> None:
    registry_calls = []

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        platform_name="Linux",
        app_paths_lookup=lambda name: registry_calls.append(name),
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is False
    assert registry_calls == []


def test_windows_registry_discovery_falls_back_to_start_menu(
    tmp_path,
) -> None:
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "Test Editor.lnk"
    shortcut.write_text("fake shortcut")

    opened = []

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        startfile=lambda path: opened.append(path),
        platform_name="Windows",
        search_directories=[],
        start_menu_directories=[start_menu],
        app_paths_lookup=lambda name: None,
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is True
    assert result.data["launch_type"] == "shortcut"
    assert opened == [str(shortcut.resolve())]


def test_windows_registry_discovery_ignores_missing_executable(
    tmp_path,
) -> None:
    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        platform_name="Windows",
        search_directories=[],
        start_menu_directories=[],
        app_paths_lookup=lambda name: str(
            tmp_path / "missing-editor.exe"
        ),
    )

    result = launcher.open_application({"app_id": "test_editor"})

    assert result.success is False

def test_command_executor_registers_application_open() -> None:
    registry = make_registry()

    launcher = ApplicationLauncher(
        registry,
        which=lambda name: r"C:\Apps\test-editor.exe",
        popen=lambda *args, **kwargs: FakeProcess(),
    )

    executor = create_command_executor(
        application_launcher=launcher,
    )

    result = executor.execute(
        ActionRequest(
            action="application.open",
            parameters={"app_id": "test_editor"},
        )
    )

    assert result.success is True
    assert result.message == "Opening Test Editor."

def test_application_index_lists_applications_alphabetically(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    for name in ("Spotify", "Discord", "Visual Studio Code", "Chrome"):
        (start_menu / f"{name}.lnk").write_text("shortcut")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)

    assert index.refresh() == 4

    applications = index.list_applications()

    names = [application.display_name for application in applications]

    assert names == [
        "Chrome",
        "Discord",
        "Spotify",
        "Visual Studio Code",
    ]

def test_unknown_application_uses_google_search_fallback() -> None:
    website_calls: list[dict[str, object]] = []

    class FakeWebsiteLauncher:
        def open_website(self, parameters):
            website_calls.append(dict(parameters))
            return SimpleNamespace(
                success=True,
                message="Website opened.",
            )

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        website_launcher=FakeWebsiteLauncher(),
    )

    result = launcher.open_application(
        {"app_id": "Visual Studio Code"}
    )

    expected_url = (
        "https://www.google.com/search?"
        "q=Visual+Studio+Code+official+website"
    )

    assert result.success is True
    assert result.data["website_fallback"] is True
    assert result.data["fallback_type"] == "google_search"
    assert result.data["website_url"] == expected_url
    assert website_calls == [{"url": expected_url}]


def test_google_search_fallback_reports_website_failure() -> None:
    website_calls: list[dict[str, object]] = []

    class FakeWebsiteLauncher:
        def open_website(self, parameters):
            website_calls.append(dict(parameters))
            return SimpleNamespace(
                success=False,
                message="Browser could not open the URL.",
            )

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        website_launcher=FakeWebsiteLauncher(),
    )

    result = launcher.open_application(
        {"app_id": "Unknown Application"}
    )

    assert result.success is False
    assert "web fallback failed" in result.message
    assert "Browser could not open the URL." in result.message
    assert len(website_calls) == 1

def test_registered_application_uses_official_website_fallback() -> None:
    website_calls: list[dict[str, object]] = []

    class FakeWebsiteLauncher:
        def open_website(self, parameters):
            website_calls.append(dict(parameters))
            return SimpleNamespace(
                success=True,
                message="Website opened.",
            )

    registry = ApplicationRegistry()
    registry.register(
        ApplicationDefinition(
            app_id="test_service",
            display_name="Test Service",
            aliases=("test service",),
            executable_hint="test-service.exe",
            website_url="https://example.com",
        )
    )

    launcher = ApplicationLauncher(
        registry,
        which=lambda name: None,
        platform_name="Linux",
        website_launcher=FakeWebsiteLauncher(),
    )

    result = launcher.open_application(
        {"app_id": "test_service"}
    )

    assert result.success is True
    assert result.data["website_fallback"] is True
    assert result.data["fallback_type"] == "official_website"
    assert result.data["website_url"] == "https://example.com"
    assert website_calls == [
        {"url": "https://example.com"}
    ]


def test_official_website_fallback_reports_failure() -> None:
    website_calls: list[dict[str, object]] = []

    class FakeWebsiteLauncher:
        def open_website(self, parameters):
            website_calls.append(dict(parameters))
            return SimpleNamespace(
                success=False,
                message="Website could not be opened.",
            )

    registry = ApplicationRegistry()
    registry.register(
        ApplicationDefinition(
            app_id="test_service",
            display_name="Test Service",
            aliases=("test service",),
            executable_hint="test-service.exe",
            website_url="https://example.com",
        )
    )

    launcher = ApplicationLauncher(
        registry,
        which=lambda name: None,
        platform_name="Linux",
        website_launcher=FakeWebsiteLauncher(),
    )

    result = launcher.open_application(
        {"app_id": "test_service"}
    )

    assert result.success is False
    assert "web fallback failed" in result.message
    assert "Website could not be opened." in result.message
    assert website_calls == [
        {"url": "https://example.com"}
    ]

def test_command_executor_supports_google_search_fallback() -> None:
    website_calls: list[dict[str, object]] = []

    class FakeWebsiteLauncher:
        def open_website(self, parameters):
            website_calls.append(dict(parameters))
            return SimpleNamespace(
                success=True,
                message="Website opened.",
            )

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        website_launcher=FakeWebsiteLauncher(),
    )

    executor = create_command_executor(
        application_launcher=launcher,
    )

    result = executor.execute(
        ActionRequest(
            action="application.open",
            parameters={"app_id": "Unknown Tool"},
        )
    )

    expected_url = (
        "https://www.google.com/search?"
        "q=Unknown+Tool+official+website"
    )

    assert result.success is True
    assert result.data["website_fallback"] is True
    assert result.data["fallback_type"] == "google_search"
    assert result.data["website_url"] == expected_url
    assert website_calls == [{"url": expected_url}]


def test_command_executor_propagates_fallback_failure() -> None:
    website_calls: list[dict[str, object]] = []

    class FakeWebsiteLauncher:
        def open_website(self, parameters):
            website_calls.append(dict(parameters))
            return SimpleNamespace(
                success=False,
                message="Browser launch failed.",
            )

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        website_launcher=FakeWebsiteLauncher(),
    )

    executor = create_command_executor(
        application_launcher=launcher,
    )

    result = executor.execute(
        ActionRequest(
            action="application.open",
            parameters={"app_id": "Unknown Tool"},
        )
    )

    assert result.success is False
    assert "Browser launch failed." in result.message

def test_google_search_fallback_encodes_special_characters() -> None:
    website_calls: list[dict[str, object]] = []

    class FakeWebsiteLauncher:
        def open_website(self, parameters):
            website_calls.append(dict(parameters))
            return SimpleNamespace(
                success=True,
                message="Website opened.",
            )

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        website_launcher=FakeWebsiteLauncher(),
    )

    result = launcher.open_application(
        {"app_id": "My App & Tools"}
    )

    expected_url = (
        "https://www.google.com/search?"
        "q=My+App+%26+Tools+official+website"
    )

    assert result.success is True
    assert website_calls == [{"url": expected_url}]
    assert result.data["website_url"] == expected_url


def test_website_launcher_unexpected_exception_is_handled() -> None:
    class FailingWebsiteLauncher:
        def open_website(self, parameters):
            raise RuntimeError("Unexpected browser error")

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        website_launcher=FailingWebsiteLauncher(),
    )

    result = launcher.open_application(
        {"app_id": "Unknown Application"}
    )

    assert result.success is False
    assert "unexpected" in result.message.lower()


def test_executable_discovery_unexpected_exception_is_handled() -> None:
    def failing_which(name: str) -> str | None:
        raise RuntimeError("PATH discovery failed")

    launcher = ApplicationLauncher(
        make_registry(),
        which=failing_which,
    )

    result = launcher.open_application(
        {"app_id": "test_editor"}
    )

    assert result.success is False
    assert "unexpected" in result.message.lower()


def test_registry_lookup_unexpected_exception_is_handled() -> None:
    def failing_registry_lookup(name: str) -> str | None:
        raise RuntimeError("Registry lookup failed")

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        platform_name="Windows",
        search_directories=[],
        start_menu_directories=[],
        app_paths_lookup=failing_registry_lookup,
    )

    result = launcher.open_application(
        {"app_id": "test_editor"}
    )

    assert result.success is False
    assert "unexpected" in result.message.lower()


def test_shortcut_launcher_unexpected_exception_is_handled(
    tmp_path,
) -> None:
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "Test Editor.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    def failing_startfile(path: str) -> None:
        raise RuntimeError("Shortcut launch failed")

    launcher = ApplicationLauncher(
        make_registry(),
        which=lambda name: None,
        startfile=failing_startfile,
        platform_name="Windows",
        search_directories=[],
        start_menu_directories=[start_menu],
    )

    result = launcher.open_application(
        {"app_id": "test_editor"}
    )

    assert result.success is False
    assert "unexpected" in result.message.lower()

def test_discovered_application_supports_executable_target(tmp_path):
    executable = tmp_path / "test-game.exe"

    application = DiscoveredApplication(
        display_name="Test Game",
        shortcut_path=None,
        source="registry",
        launch_type="executable",
        executable_path=executable,
    )

    assert application.display_name == "Test Game"
    assert application.shortcut_path is None
    assert application.source == "registry"
    assert application.launch_type == "executable"
    assert application.executable_path == executable


def test_discovered_application_supports_store_identifier():
    application = DiscoveredApplication(
        display_name="Test Store App",
        shortcut_path=None,
        source="microsoft_store",
        launch_type="app_user_model_id",
        app_user_model_id="Example.App_123!App",
    )

    assert application.launch_type == "app_user_model_id"
    assert application.app_user_model_id == "Example.App_123!App"

def test_discovery_finds_registry_applications(tmp_path):
    registry_entries = [
        {"display_name": "Registry App"},
        {"display_name": "Another App"},
    ]

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
        registry_provider=lambda: registry_entries,
    )

    applications = discovery.discover()

    registry_apps = {
        app.display_name: app
        for app in applications
    }

    assert "Registry App" in registry_apps
    assert "Another App" in registry_apps

    application = registry_apps["Registry App"]

    assert application.shortcut_path is None
    assert application.source == "windows_registry"
    assert application.launch_type == "registry"


def test_start_menu_application_takes_precedence_over_registry(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "Spotify.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
        registry_provider=lambda: [
            {"display_name": "Spotify"},
        ],
    )

    applications = discovery.discover()

    spotify_apps = [
        app for app in applications
        if app.display_name.casefold() == "spotify"
    ]

    assert len(spotify_apps) == 1
    assert spotify_apps[0].source == "start_menu"
    assert spotify_apps[0].shortcut_path == shortcut.resolve()


def test_registry_discovery_ignores_invalid_entries(tmp_path):
    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
        registry_provider=lambda: [
            {"display_name": ""},
            {"display_name": "   "},
            {"display_name": None},
            {"other_field": "Invalid"},
            "Invalid Entry",
            {"display_name": "Valid App"},
        ],
    )

    applications = discovery.discover()

    assert [app.display_name for app in applications] == [
        "Valid App"
    ]


def test_registry_discovery_handles_provider_failure(tmp_path):
    def failing_provider():
        raise OSError("Registry unavailable")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
        registry_provider=failing_provider,
    )

    assert discovery.discover() == ()


def test_registry_discovery_removes_duplicate_names(tmp_path):
    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
        registry_provider=lambda: [
            {"display_name": "Example App"},
            {"display_name": "example app"},
        ],
    )

    applications = discovery.discover()

    assert len(applications) == 1
    assert applications[0].display_name == "Example App"
def test_registry_discovery_extracts_valid_display_icon(tmp_path):
    executable = tmp_path / "example.exe"
    executable.write_text("test executable", encoding="utf-8")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
        registry_provider=lambda: [
            {
                "display_name": "Example App",
                "display_icon": f'"{executable}",0',
            },
        ],
    )

    applications = discovery.discover()

    assert len(applications) == 1
    assert applications[0].executable_path == executable.resolve()


def test_registry_discovery_rejects_missing_executable(tmp_path):
    missing_executable = tmp_path / "missing.exe"

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
        registry_provider=lambda: [
            {
                "display_name": "Missing App",
                "display_icon": str(missing_executable),
            },
        ],
    )

    applications = discovery.discover()

    assert len(applications) == 1
    assert applications[0].executable_path is None


def test_registry_discovery_rejects_non_executable_display_icon(
    tmp_path,
):
    icon = tmp_path / "application.ico"
    icon.write_text("test icon", encoding="utf-8")

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
        registry_provider=lambda: [
            {
                "display_name": "Icon App",
                "display_icon": str(icon),
            },
        ],
    )

    applications = discovery.discover()

    assert len(applications) == 1
    assert applications[0].executable_path is None

def test_launcher_opens_registry_discovered_executable(tmp_path):
    executable = tmp_path / "example.exe"
    executable.write_text("fake executable", encoding="utf-8")

    application = DiscoveredApplication(
        display_name="Example App",
        shortcut_path=None,
        source="windows_registry",
        launch_type="registry",
        executable_path=executable,
    )

    calls = []

    def fake_popen(command, **kwargs):
        calls.append((command, kwargs))
        return FakeProcess()

    resolver = SimpleNamespace(
        resolve=lambda name: application,
    )

    launcher = ApplicationLauncher(
        make_registry(),
        popen=fake_popen,
        platform_name="windows",
        application_resolver=resolver,
    )

    result = launcher.open_application(
        {"app_id": "Example App"}
    )

    assert result.success is True
    assert len(calls) == 1
    assert calls[0][0] == [str(executable.resolve())]
    assert calls[0][1]["shell"] is False
    assert result.data["launch_type"] == "registry"


def test_launcher_rejects_registry_application_without_executable():
    application = DiscoveredApplication(
        display_name="Missing App",
        shortcut_path=None,
        source="windows_registry",
        launch_type="registry",
        executable_path=None,
    )

    calls = []

    resolver = SimpleNamespace(
        resolve=lambda name: application,
    )

    launcher = ApplicationLauncher(
        make_registry(),
        popen=lambda *args, **kwargs: calls.append(args),
        application_resolver=resolver,
    )

    result = launcher.open_application(
        {"app_id": "Missing App"}
    )

    assert result.success is False
    assert calls == []


def test_launcher_rejects_missing_registry_executable(tmp_path):
    application = DiscoveredApplication(
        display_name="Missing App",
        shortcut_path=None,
        source="windows_registry",
        launch_type="registry",
        executable_path=tmp_path / "missing.exe",
    )

    calls = []

    resolver = SimpleNamespace(
        resolve=lambda name: application,
    )

    launcher = ApplicationLauncher(
        make_registry(),
        popen=lambda *args, **kwargs: calls.append(args),
        application_resolver=resolver,
    )

    result = launcher.open_application(
        {"app_id": "Missing App"}
    )

    assert result.success is False
    assert calls == []


def test_launcher_rejects_non_exe_registry_path(tmp_path):
    invalid_file = tmp_path / "application.txt"
    invalid_file.write_text("not executable", encoding="utf-8")

    application = DiscoveredApplication(
        display_name="Invalid App",
        shortcut_path=None,
        source="windows_registry",
        launch_type="registry",
        executable_path=invalid_file,
    )

    calls = []

    resolver = SimpleNamespace(
        resolve=lambda name: application,
    )

    launcher = ApplicationLauncher(
        make_registry(),
        popen=lambda *args, **kwargs: calls.append(args),
        application_resolver=resolver,
    )

    result = launcher.open_application(
        {"app_id": "Invalid App"}
    )

    assert result.success is False
    assert calls == []

def test_discovered_application_preserves_shortcut_compatibility(
    tmp_path,
):
    shortcut = tmp_path / "Spotify.lnk"

    application = DiscoveredApplication(
        "Spotify",
        shortcut,
    )

    assert application.display_name == "Spotify"
    assert application.shortcut_path == shortcut
    assert application.source == "start_menu"
    assert application.launch_type == "shortcut"


def test_installed_application_takes_priority_over_official_website():
    website_calls = []
    launch_calls = []

    registry = ApplicationRegistry()
    registry.register(
        ApplicationDefinition(
            app_id="test_service",
            display_name="Test Service",
            aliases=("test service",),
            executable_hint="test-service.exe",
            website_url="https://example.com",
        )
    )

    def fake_popen(command, **kwargs):
        launch_calls.append((command, kwargs))
        return FakeProcess()

    class FakeWebsiteLauncher:
        def open_website(self, parameters):
            website_calls.append(dict(parameters))
            return SimpleNamespace(
                success=True,
                message="Website opened.",
            )

    launcher = ApplicationLauncher(
        registry,
        which=lambda name: r"C:\Apps\test-service.exe",
        popen=fake_popen,
        platform_name="Linux",
        website_launcher=FakeWebsiteLauncher(),
    )

    result = launcher.open_application(
        {"app_id": "test_service"}
    )

    assert result.success is True
    assert result.message == "Opening Test Service."
    assert len(launch_calls) == 1
    assert launch_calls[0][0] == [
        r"C:\Apps\test-service.exe"
    ]
    assert launch_calls[0][1]["shell"] is False
    assert website_calls == []


@pytest.mark.parametrize(
    "registry_entry",
    [
        {
            "display_name": "System Component",
            "SystemComponent": 1,
        },
        {
            "display_name": "Hidden App",
            "NoDisplay": 1,
        },
        {
            "display_name": "Child App",
            "ParentKeyName": "Parent",
        },
        {
            "display_name": "Release App",
            "ReleaseType": "Update",
        },
    ],
)
def test_registry_discovery_filters_non_user_applications(
    tmp_path,
    registry_entry,
):
    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[tmp_path],
        registry_provider=lambda: [registry_entry],
    )

    assert discovery.discover() == ()


def test_start_menu_discovery_resolver_and_launcher_integration(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "My Test Application.lnk"
    shortcut.write_text(
        "fake shortcut",
        encoding="utf-8",
    )

    # 1. Use the actual Windows Start Menu discovery component.
    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    # 2. Connect discovery to the actual application index.
    index = ApplicationIndex(discovery)

    # 3. Connect the index to the actual resolver.
    registry = ApplicationRegistry()
    resolver = ApplicationResolver(
        registry,
        index,
    )

    launch_calls = []
    website_calls = []

    def fake_startfile(path):
        launch_calls.append(path)

    class FakeWebsiteLauncher:
        def open_website(self, parameters):
            website_calls.append(dict(parameters))
            return SimpleNamespace(
                success=True,
                message="Website opened.",
            )

    # 4. Inject the actual resolver into the launcher.
    launcher = ApplicationLauncher(
        registry,
        application_resolver=resolver,
        startfile=fake_startfile,
        platform_name="Windows",
        website_launcher=FakeWebsiteLauncher(),
    )

    # 5. Resolve and launch through the complete integration.
    result = launcher.open_application(
        {"app_id": "My Test Application"}
    )

    # 6. Verify the complete result.
    assert result.success is True
    assert result.data["discovered"] is True
    assert result.data["display_name"] == "My Test Application"
    assert result.data["launch_type"] == "shortcut"
    assert result.data["executable"] == str(shortcut.resolve())

    # The actual Start Menu shortcut must be launched.
    assert launch_calls == [str(shortcut.resolve())]

    # Website fallback must not be used.
    assert website_calls == []

def test_whitespace_only_application_name_is_rejected() -> None:
    launcher = ApplicationLauncher(make_registry())

    result = launcher.open_application(
        {"app_id": "     "}
    )

    assert result.success is False
    assert "application name" in result.message.lower()


def test_manual_display_name_cannot_collide_with_existing_display_name():
    registry = ApplicationRegistry()

    first_application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("vs code",),
        executable_hint="code.exe",
    )

    second_application = ApplicationDefinition(
        app_id="sublime_text",
        display_name="  VISUAL   STUDIO CODE  ",
        aliases=("sublime",),
        executable_hint="sublime_text.exe",
    )

    registry.register(first_application)

    with pytest.raises(ValueError, match="already registered"):
        registry.register(second_application)

    assert registry.resolve("visual studio code") == first_application
    assert registry.get("sublime_text") is None
    assert registry.list_applications() == (first_application,)

def test_unregister_removes_application_and_all_aliases():
    registry = ApplicationRegistry()

    application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("vs code", "editor"),
        executable_hint="code.exe",
    )

    registry.register(application)

    assert registry.resolve("Visual Studio Code") == application
    assert registry.resolve("vs code") == application
    assert registry.resolve("editor") == application

    assert registry.unregister("visual_studio_code") is True

    assert registry.get("visual_studio_code") is None
    assert registry.resolve("Visual Studio Code") is None
    assert registry.resolve("vs code") is None
    assert registry.resolve("editor") is None
    assert registry.list_applications() == ()

    replacement = ApplicationDefinition(
        app_id="sublime_text",
        display_name="Sublime Text",
        aliases=("editor",),
        executable_hint="sublime_text.exe",
    )

    registry.register(replacement)

    assert registry.resolve("editor") == replacement

@pytest.mark.parametrize(
    "app_id",
    [
        "",
        "   ",
        "unknown_application",
        None,
        123,
    ],
)

def test_unregister_invalid_or_unknown_application_returns_false(
    app_id,
):
    registry = ApplicationRegistry()

    application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("vs code", "editor"),
        executable_hint="code.exe",
    )

    registry.register(application)

    assert registry.unregister(app_id) is False

    # The existing application must remain untouched.
    assert registry.get("visual_studio_code") == application
    assert registry.resolve("vs code") == application
    assert registry.resolve("editor") == application
    assert registry.list_applications() == (application,)


def test_unregister_normalizes_application_id():
    registry = ApplicationRegistry()

    application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("vs code", "editor"),
        executable_hint="code.exe",
    )

    registry.register(application)

    assert registry.unregister(
        "  VISUAL_STUDIO_CODE  "
    ) is True

    assert registry.get("visual_studio_code") is None
    assert registry.resolve("Visual Studio Code") is None
    assert registry.resolve("vs code") is None
    assert registry.resolve("editor") is None
    assert registry.list_applications() == ()

def test_repeated_application_unregistration_returns_false():
    registry = ApplicationRegistry()

    application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("vs code", "editor"),
        executable_hint="code.exe",
    )

    registry.register(application)

    assert registry.unregister("visual_studio_code") is True
    assert registry.unregister("visual_studio_code") is False

    assert registry.get("visual_studio_code") is None
    assert registry.resolve("vs code") is None
    assert registry.resolve("editor") is None
    assert registry.list_applications() == ()

def test_unregistered_manual_application_falls_back_to_discovered_application(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "Test Editor.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    registry = ApplicationRegistry()

    manual_application = ApplicationDefinition(
        app_id="test_editor",
        display_name="Test Editor",
        aliases=("editor",),
        executable_hint="test-editor.exe",
    )

    registry.register(manual_application)

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    index = ApplicationIndex(discovery)

    resolver = ApplicationResolver(
        registry,
        index,
    )

    # Manual registration must have priority initially.
    application = resolver.resolve("Test Editor")

    assert application == manual_application
    assert not isinstance(application, DiscoveredApplication)

    # Remove the manual application.
    assert registry.unregister("test_editor") is True

    # The discovered application should now be available.
    application = resolver.resolve("Test Editor")

    assert application is not None
    assert isinstance(application, DiscoveredApplication)
    assert application.display_name == "Test Editor"
    assert application.shortcut_path == shortcut.resolve()

def test_unregistered_manual_alias_falls_back_to_discovered_application(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "VS Code.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    registry = ApplicationRegistry()

    manual_application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("vs code",),
        executable_hint="code.exe",
    )

    registry.register(manual_application)

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    index = ApplicationIndex(discovery)

    resolver = ApplicationResolver(
        registry,
        index,
    )

    # The manual alias must resolve to the registered application first.
    application = resolver.resolve("VS Code")

    assert application == manual_application
    assert not isinstance(application, DiscoveredApplication)

    # Unregister the manual application and its alias.
    assert registry.unregister("visual_studio_code") is True
    assert registry.resolve("vs code") is None

    # The same lookup should now resolve the discovered application.
    application = resolver.resolve("VS Code")

    assert application is not None
    assert isinstance(application, DiscoveredApplication)
    assert application.display_name == "VS Code"
    assert application.shortcut_path == shortcut.resolve()

def test_reregistered_manual_application_regains_priority(
    tmp_path,
):
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "Test Editor.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    registry = ApplicationRegistry()

    manual_application = ApplicationDefinition(
        app_id="test_editor",
        display_name="Test Editor",
        aliases=("editor",),
        executable_hint="test-editor.exe",
    )

    registry.register(manual_application)

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )
    index = ApplicationIndex(discovery)
    resolver = ApplicationResolver(registry, index)

    # Manual alias initially resolves to the manual application.
    application = resolver.resolve("Editor")
    assert application == manual_application

    # Unregister the manual application.
    assert registry.unregister("test_editor") is True

    # Discovery uses the display name, not the manual-only alias.
    discovered = resolver.resolve("Test Editor")

    assert isinstance(discovered, DiscoveredApplication)
    assert discovered.shortcut_path == shortcut.resolve()

    # Register the same manual application again.
    registry.register(manual_application)

    # The manual alias must work again and regain priority.
    application = resolver.resolve("Editor")

    assert application == manual_application
    assert not isinstance(application, DiscoveredApplication)

def test_repeated_unregistration_preserves_reassigned_alias():
    registry = ApplicationRegistry()

    original_application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("editor",),
        executable_hint="code.exe",
    )

    replacement_application = ApplicationDefinition(
        app_id="sublime_text",
        display_name="Sublime Text",
        aliases=("editor",),
        executable_hint="sublime_text.exe",
    )

    # Register the original application.
    registry.register(original_application)

    # Unregister it.
    assert registry.unregister("visual_studio_code") is True

    # Reassign its old alias to another application.
    registry.register(replacement_application)

    assert registry.resolve("editor") == replacement_application

    # Repeating the old unregistration must not affect the replacement.
    assert registry.unregister("visual_studio_code") is False

    assert registry.get("sublime_text") == replacement_application
    assert registry.resolve("editor") == replacement_application
    assert registry.list_applications() == (replacement_application,)

def test_resolver_uses_replacement_application_after_alias_reassignment():
    registry = ApplicationRegistry()

    original_application = ApplicationDefinition(
        app_id="visual_studio_code",
        display_name="Visual Studio Code",
        aliases=("editor",),
        executable_hint="code.exe",
    )

    replacement_application = ApplicationDefinition(
        app_id="sublime_text",
        display_name="Sublime Text",
        aliases=("editor",),
        executable_hint="sublime_text.exe",
    )

    resolver = ApplicationResolver(
        registry,
        ApplicationIndex(
            WindowsApplicationDiscovery(
                start_menu_directories=[],
            )
        ),
    )

    registry.register(original_application)

    assert resolver.resolve("editor") == original_application

    # Remove the original registration.
    assert registry.unregister("visual_studio_code") is True

    # Register a replacement using the same alias.
    registry.register(replacement_application)

    # The resolver must return the replacement immediately.
    application = resolver.resolve("editor")

    assert application == replacement_application
    assert application.app_id == "sublime_text"
    assert application.display_name == "Sublime Text"
    
def test_discovery_skips_missing_start_menu_directory(tmp_path) -> None:
    missing_directory = tmp_path / "MissingStartMenu"

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[missing_directory],
    )

    applications = discovery.discover()

    assert applications == ()
    
def test_discovery_skips_non_file_shortcut(tmp_path, monkeypatch) -> None:
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "NotAFile.lnk"
    shortcut.mkdir()

    original_is_file = Path.is_file

    def fake_is_file(self):
        if self == shortcut:
            return False
        return original_is_file(self)

    monkeypatch.setattr(Path, "is_file", fake_is_file)

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    applications = discovery.discover()

    assert applications == ()
    
def test_discovery_skips_shortcut_with_whitespace_name(tmp_path) -> None:
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    (start_menu / "   .lnk").write_text(
        "fake shortcut",
        encoding="utf-8",
    )

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    applications = discovery.discover()

    assert applications == ()
    
def test_discovery_skips_shortcut_when_resolve_raises_os_error(
    tmp_path,
    monkeypatch,
) -> None:
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    shortcut = start_menu / "Broken.lnk"
    shortcut.write_text("fake shortcut", encoding="utf-8")

    original_resolve = Path.resolve

    def fake_resolve(self, *args, **kwargs):
        if self == shortcut:
            raise OSError("Simulated shortcut resolution failure")
        return original_resolve(self, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", fake_resolve)

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    applications = discovery.discover()

    assert applications == ()
    
def test_discovery_handles_directory_scanning_os_error(
    tmp_path,
    monkeypatch,
) -> None:
    start_menu = tmp_path / "StartMenu"
    start_menu.mkdir()

    original_rglob = Path.rglob

    def fake_rglob(self, pattern):
        if self == start_menu:
            raise OSError("Simulated directory scanning failure")
        return original_rglob(self, pattern)

    monkeypatch.setattr(Path, "rglob", fake_rglob)

    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu],
    )

    applications = discovery.discover()

    assert applications == ()
    
def test_app_paths_lookup_returns_none_on_non_windows(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "app.automation.application_launcher.platform.system",
        lambda: "Linux",
    )

    result = ApplicationLauncher._lookup_windows_app_path(
        "example.exe"
    )

    assert result is None
    
def test_app_paths_lookup_returns_none_when_winreg_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.automation.application_launcher.platform.system",
        lambda: "Windows",
    )
    monkeypatch.setitem(sys.modules, "winreg", None)

    result = ApplicationLauncher._lookup_windows_app_path("example.exe")

    assert result is None
    
def test_app_paths_lookup_returns_valid_executable(monkeypatch, tmp_path) -> None:
    executable = tmp_path / "example.exe"
    executable.write_text("test executable")

    class FakeRegistryKey:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

    fake_winreg = SimpleNamespace(
        HKEY_CURRENT_USER=1,
        HKEY_LOCAL_MACHINE=2,
        OpenKey=lambda root, path: FakeRegistryKey(),
        QueryValueEx=lambda key, name: (str(executable), 1),
    )

    monkeypatch.setattr(
        "app.automation.application_launcher.platform.system",
        lambda: "Windows",
    )
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    result = ApplicationLauncher._lookup_windows_app_path("example.exe")

    assert result == str(executable.resolve())
    
def test_app_paths_lookup_ignores_non_string_registry_value(monkeypatch) -> None:
    class FakeRegistryKey:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

    fake_winreg = SimpleNamespace(
        HKEY_CURRENT_USER=1,
        HKEY_LOCAL_MACHINE=2,
        OpenKey=lambda root, path: FakeRegistryKey(),
        QueryValueEx=lambda key, name: (None, 1),
    )

    monkeypatch.setattr(
        "app.automation.application_launcher.platform.system",
        lambda: "Windows",
    )
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    result = ApplicationLauncher._lookup_windows_app_path("example.exe")

    assert result is None
    
def test_app_paths_lookup_ignores_empty_registry_value(monkeypatch) -> None:
    class FakeRegistryKey:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

    fake_winreg = SimpleNamespace(
        HKEY_CURRENT_USER=1,
        HKEY_LOCAL_MACHINE=2,
        OpenKey=lambda root, path: FakeRegistryKey(),
        QueryValueEx=lambda key, name: ("   ", 1),
    )

    monkeypatch.setattr(
        "app.automation.application_launcher.platform.system",
        lambda: "Windows",
    )
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    result = ApplicationLauncher._lookup_windows_app_path("example.exe")

    assert result is None
    
def test_app_paths_lookup_handles_registry_access_error(monkeypatch) -> None:
    def raise_registry_error(root, path):
        raise OSError("Registry access denied")

    fake_winreg = SimpleNamespace(
        HKEY_CURRENT_USER=1,
        HKEY_LOCAL_MACHINE=2,
        OpenKey=raise_registry_error,
        QueryValueEx=lambda key, name: ("unused", 1),
    )

    monkeypatch.setattr(
        "app.automation.application_launcher.platform.system",
        lambda: "Windows",
    )
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    result = ApplicationLauncher._lookup_windows_app_path("example.exe")

    assert result is None
    
def test_app_paths_lookup_handles_invalid_registry_value(monkeypatch) -> None:
    class FakeRegistryKey:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

    def raise_value_error(key, name):
        raise ValueError("Invalid registry value")

    fake_winreg = SimpleNamespace(
        HKEY_CURRENT_USER=1,
        HKEY_LOCAL_MACHINE=2,
        OpenKey=lambda root, path: FakeRegistryKey(),
        QueryValueEx=raise_value_error,
    )

    monkeypatch.setattr(
        "app.automation.application_launcher.platform.system",
        lambda: "Windows",
    )
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    result = ApplicationLauncher._lookup_windows_app_path("example.exe")

    assert result is None
    
def test_find_windows_executable_rejects_path_hint(monkeypatch) -> None:
    launcher = object.__new__(ApplicationLauncher)

    monkeypatch.setattr(
        ApplicationLauncher,
        "_windows_search_directories",
        lambda self: (),
    )

    result = launcher._find_windows_executable(
        r"C:\Tools\example.exe"
    )

    assert result is None
    
def test_find_windows_executable_handles_os_error(monkeypatch, tmp_path) -> None:
    launcher = object.__new__(ApplicationLauncher)

    monkeypatch.setattr(
        ApplicationLauncher,
        "_windows_search_directories",
        lambda self: (tmp_path,),
    )

    def raise_os_error(self):
        raise OSError("File-system access denied")

    monkeypatch.setattr(Path, "is_file", raise_os_error)

    result = launcher._find_windows_executable("example.exe")

    assert result is None
    
def test_find_windows_shortcut_skips_empty_safe_filename(monkeypatch, tmp_path) -> None:
    launcher = object.__new__(ApplicationLauncher)

    monkeypatch.setattr(
        ApplicationLauncher,
        "_windows_start_menu_directories",
        lambda self: (tmp_path,),
    )

    result = launcher._find_windows_shortcut(
        "///",
        (),
    )

    assert result is None

def test_find_windows_shortcut_handles_os_error(monkeypatch, tmp_path) -> None:
    launcher = object.__new__(ApplicationLauncher)

    monkeypatch.setattr(
        ApplicationLauncher,
        "_windows_start_menu_directories",
        lambda self: (tmp_path,),
    )

    def raise_os_error(self):
        raise OSError("Shortcut access denied")

    monkeypatch.setattr(Path, "is_file", raise_os_error)

    result = launcher._find_windows_shortcut(
        "Example Application",
        (),
    )

    assert result is None
    
def test_open_application_rejects_non_mapping_parameters() -> None:
    launcher = object.__new__(ApplicationLauncher)

    result = launcher.open_application([])

    assert result.success is False
    assert result.message == "Invalid application parameters."
    
def test_open_application_handles_resolver_exception() -> None:
    launcher = object.__new__(ApplicationLauncher)

    def raise_resolver_error(name):
        raise RuntimeError("Resolver failure")

    launcher._resolve_application = raise_resolver_error

    result = launcher.open_application({"app_id": "example"})

    assert result.success is False
    assert result.message == (
        "An unexpected error occurred while resolving example."
    )
    
def test_open_application_rejects_discovered_app_without_shortcut_path() -> None:
    from app.automation.application_discovery import DiscoveredApplication

    launcher = object.__new__(ApplicationLauncher)
    application = DiscoveredApplication(
        display_name="Test App",
        shortcut_path=None,
        launch_type="shortcut",
    )
    launcher._resolve_application = lambda name: application

    result = launcher.open_application({"app_id": "test-app"})

    assert result.success is False
    assert result.message == "Test App has no Start Menu shortcut."
    
def test_open_application_rejects_missing_discovered_shortcut(
    tmp_path: Path,
) -> None:
    from app.automation.application_discovery import DiscoveredApplication

    launcher = object.__new__(ApplicationLauncher)
    missing_shortcut = tmp_path / "missing-app.lnk"

    application = DiscoveredApplication(
        display_name="Test App",
        shortcut_path=missing_shortcut,
        launch_type="shortcut",
    )
    launcher._resolve_application = lambda name: application

    result = launcher.open_application({"app_id": "test-app"})

    assert result.success is False
    assert result.message == (
        "Test App was not found. "
        "Its Start Menu shortcut is no longer available."
    )
    
def test_open_application_handles_shortcut_verification_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.automation.application_discovery import DiscoveredApplication

    launcher = object.__new__(ApplicationLauncher)
    shortcut = tmp_path / "test-app.lnk"

    application = DiscoveredApplication(
        display_name="Test App",
        shortcut_path=shortcut,
        launch_type="shortcut",
    )
    launcher._resolve_application = lambda name: application

    def raise_os_error(self) -> bool:
        raise OSError("Access denied")

    monkeypatch.setattr(Path, "is_file", raise_os_error)

    result = launcher.open_application({"app_id": "test-app"})

    assert result.success is False
    assert result.message == (
        "Could not verify the shortcut for Test App."
    )
    
def test_open_application_rejects_registry_app_without_executable_path() -> None:
    from app.automation.application_discovery import DiscoveredApplication

    launcher = object.__new__(ApplicationLauncher)
    application = DiscoveredApplication(
        display_name="Test App",
        shortcut_path=None,
        launch_type="registry",
        executable_path=None,
    )
    launcher._resolve_application = lambda name: application

    result = launcher.open_application({"app_id": "test-app"})

    assert result.success is False
    assert result.message == (
        "Test App was discovered in Windows Registry, "
        "but no verified executable path is available."
    )
    
def test_open_application_rejects_missing_registry_executable(
    tmp_path: Path,
) -> None:
    from app.automation.application_discovery import DiscoveredApplication

    launcher = object.__new__(ApplicationLauncher)
    missing_executable = tmp_path / "missing-app.exe"

    application = DiscoveredApplication(
        display_name="Test App",
        shortcut_path=None,
        launch_type="registry",
        executable_path=missing_executable,
    )
    launcher._resolve_application = lambda name: application

    result = launcher.open_application({"app_id": "test-app"})

    assert result.success is False
    assert result.message == (
        "The executable for Test App is no longer available."
    )
    
def test_open_application_handles_registry_executable_verification_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.automation.application_discovery import DiscoveredApplication

    launcher = object.__new__(ApplicationLauncher)
    executable = tmp_path / "test-app.exe"

    application = DiscoveredApplication(
        display_name="Test App",
        shortcut_path=None,
        launch_type="registry",
        executable_path=executable,
    )
    launcher._resolve_application = lambda name: application

    def raise_os_error(self) -> bool:
        raise OSError("Access denied")

    monkeypatch.setattr(Path, "is_file", raise_os_error)

    result = launcher.open_application({"app_id": "test-app"})

    assert result.success is False
    assert result.message == (
        "Could not verify the executable for Test App."
    )
    
def test_open_application_rejects_invalid_registry_executable_extension(
    tmp_path: Path,
) -> None:
    from app.automation.application_discovery import DiscoveredApplication

    launcher = object.__new__(ApplicationLauncher)
    invalid_executable = tmp_path / "test-app.txt"

    application = DiscoveredApplication(
        display_name="Test App",
        shortcut_path=None,
        launch_type="registry",
        executable_path=invalid_executable,
    )
    launcher._resolve_application = lambda name: application

    result = launcher.open_application({"app_id": "test-app"})

    assert result.success is False
    assert result.message == (
        "Rejected an invalid executable path for Test App."
    )

def test_open_application_rejects_unsupported_discovery_launch_type() -> None:
    from app.automation.application_discovery import DiscoveredApplication

    launcher = object.__new__(ApplicationLauncher)
    application = DiscoveredApplication(
        display_name="Test App",
        shortcut_path=None,
        launch_type="unsupported",
    )
    launcher._resolve_application = lambda name: application

    result = launcher.open_application({"app_id": "test-app"})

    assert result.success is False
    assert result.message == (
        "Unsupported discovery launch type for Test App."
    )
    
def test_application_index_skips_empty_display_names() -> None:
    applications = (
        DiscoveredApplication(
            display_name="",
            shortcut_path=None,
        ),
        DiscoveredApplication(
            display_name="   ",
            shortcut_path=None,
        ),
        DiscoveredApplication(
            display_name="Spotify",
            shortcut_path=None,
        ),
    )

    discovery = SimpleNamespace(
        discover=lambda: applications,
    )
    index = ApplicationIndex(discovery)

    assert index.refresh() == 1
    assert index.resolve("Spotify") is not None
    assert len(index.list_applications()) == 1
    
def test_application_index_rejects_non_string_lookup_names() -> None:
    discovery = SimpleNamespace(discover=lambda: ())
    index = ApplicationIndex(discovery)

    assert index.resolve(None) is None
    assert index.resolve(123) is None
    assert index.resolve([]) is None
    
def test_application_index_rejects_empty_lookup_names() -> None:
    discovery = SimpleNamespace(discover=lambda: ())
    index = ApplicationIndex(discovery)

    assert index.resolve("") is None
    assert index.resolve("   ") is None
    assert index.resolve("\t\n") is None