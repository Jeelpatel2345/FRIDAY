
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
import os


BLOCKED_EXECUTABLE_NAMES: frozenset[str] = frozenset({
    "cmd.exe",
    "powershell.exe",
    "pwsh.exe",
    "wscript.exe",
    "cscript.exe",
    "mshta.exe",
    "rundll32.exe",
    "regsvr32.exe",
    "msiexec.exe",
    "bitsadmin.exe",
    "certutil.exe",
    "schtasks.exe",
    "reg.exe",
    "wmic.exe",
    "bash.exe",
    "wsl.exe",
})


def is_unc_path(path_value: str | Path) -> bool:
    """Return True when a path refers to a UNC network share."""

    raw = str(path_value).strip()
    return raw.startswith("\\\\") or raw.startswith("//")


def is_safe_executable_path(path_value: str | Path) -> bool:
    """Validate that an executable path is local, .exe, and not a blocked interpreter."""

    if is_unc_path(path_value):
        return False

    path = Path(path_value)
    if path.suffix.casefold() != ".exe":
        return False

    return path.name.casefold() not in BLOCKED_EXECUTABLE_NAMES


RegistryEntry = Mapping[str, object]
RegistryProvider = Callable[[], Iterable[RegistryEntry]]


@dataclass(frozen=True, slots=True)
class DiscoveredApplication:
    """Represent an application discovered on Windows."""

    display_name: str
    shortcut_path: Path | None
    source: str = "start_menu"
    launch_type: str = "shortcut"
    executable_path: Path | None = None
    app_user_model_id: str | None = None


class WindowsApplicationDiscovery:
    """Discover applications from Start Menu and Windows Registry."""

    UNINSTALL_KEY = (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    )

    def __init__(
        self,
        start_menu_directories: Sequence[str | Path] | None = None,
        *,
        registry_provider: RegistryProvider | None = None,
    ) -> None:
        self._custom_directories = (
            tuple(Path(path).expanduser() for path in start_menu_directories)
            if start_menu_directories is not None
            else None
        )

        self._registry_provider = registry_provider

        # Custom directories isolate tests from the real system registry.
        self._use_system_registry = (
            start_menu_directories is None
            or registry_provider is not None
        )

    def _get_start_menu_directories(self) -> tuple[Path, ...]:
        """Return user and system Start Menu directories."""

        if self._custom_directories is not None:
            return self._custom_directories

        directories: list[Path] = []

        for variable in ("APPDATA", "PROGRAMDATA"):
            value = os.environ.get(variable)

            if value:
                directories.append(
                    Path(value)
                    / "Microsoft"
                    / "Windows"
                    / "Start Menu"
                    / "Programs"
                )

        return tuple(directories)

    def _read_windows_registry_entries(
        self,
    ) -> tuple[RegistryEntry, ...]:
        """Read installed application entries from Windows Registry."""

        try:
            import winreg
        except ImportError:
            return ()

        entries: list[RegistryEntry] = []

        registry_hives = (
            winreg.HKEY_LOCAL_MACHINE,
            winreg.HKEY_CURRENT_USER,
        )

        registry_views = (
            getattr(winreg, "KEY_WOW64_64KEY", 0),
            getattr(winreg, "KEY_WOW64_32KEY", 0),
        )

        access = winreg.KEY_READ

        for hive in registry_hives:
            for view in registry_views:
                try:
                    with winreg.OpenKey(
                        hive,
                        self.UNINSTALL_KEY,
                        0,
                        access | view,
                    ) as uninstall_key:

                        index = 0

                        while True:
                            try:
                                subkey_name = winreg.EnumKey(
                                    uninstall_key,
                                    index,
                                )
                                index += 1
                            except OSError:
                                break

                            try:
                                with winreg.OpenKey(
                                    uninstall_key,
                                    subkey_name,
                                ) as application_key:

                                    values: dict[str, object] = {}

                                    for value_name in (
                                        "DisplayName",
                                        "DisplayIcon",
                                        "DisplayVersion",
                                        "Publisher",
                                        "SystemComponent",
                                        "NoDisplay",
                                        "ParentKeyName",
                                        "ReleaseType",
                                    ):
                                        try:
                                            value, _ = winreg.QueryValueEx(
                                                application_key,
                                                value_name,
                                            )
                                            values[value_name] = value
                                        except OSError:
                                            continue

                                    display_name = values.get("DisplayName")

                                    if not isinstance(display_name, str):
                                        continue

                                    if not display_name.strip():
                                        continue

                                    if values.get("SystemComponent") == 1:
                                        continue

                                    if values.get("NoDisplay") == 1:
                                        continue

                                    if values.get("ParentKeyName"):
                                        continue

                                    if values.get("ReleaseType"):
                                        continue

                                    entries.append(
                                        {
                                            "display_name": display_name,
                                    "display_icon": values.get("DisplayIcon"),
                                            "source": "windows_registry",
                                        }
                                    )

                            except OSError:
                                continue

                except OSError:
                    continue

        return tuple(entries)
    @staticmethod
    def _extract_executable_path(
        display_icon: object,
    ) -> Path | None:
        """Extract and validate an executable path from DisplayIcon."""

        if not isinstance(display_icon, str):
            return None

        value = display_icon.strip()

        if not value:
            return None

        # DisplayIcon may use:
        # "C:\\Program Files\\App\\app.exe",0
        # C:\\Program Files\\App\\app.exe,0
        if value.startswith('"'):
            closing_quote = value.find('"', 1)

            if closing_quote == -1:
                return None

            executable = value[1:closing_quote].strip()
        else:
            executable = value.split(",", 1)[0].strip()

        if not executable:
            return None

        executable = os.path.expandvars(executable)

        try:
            if is_unc_path(executable):
                return None

            path = Path(executable).expanduser()

            if not is_safe_executable_path(path):
                return None

            if not path.is_file():
                return None

            resolved = path.resolve()
            if not is_safe_executable_path(resolved):
                return None

            return resolved

        except (OSError, RuntimeError, ValueError):
            return None
        
    def _discover_registry_applications(
        self,
    ) -> tuple[DiscoveredApplication, ...]:
        """Convert valid registry entries into discovered applications."""

        if not self._use_system_registry:
            return ()

        provider = (
            self._registry_provider
            if self._registry_provider is not None
            else self._read_windows_registry_entries
        )

        try:
            entries = provider()
        except (OSError, RuntimeError):
            return ()

        discovered: list[DiscoveredApplication] = []
        seen_names: set[str] = set()

        for entry in entries:
            if not isinstance(entry, Mapping):
                continue

            display_name = entry.get("display_name")

            if not isinstance(display_name, str):
                continue

            display_name = display_name.strip()

            if not display_name:
                continue

            # Exclude non-user-facing Windows applications.
            if entry.get("SystemComponent") == 1:
                continue

            if entry.get("NoDisplay") == 1:
                continue

            if entry.get("ParentKeyName"):
                continue

            if entry.get("ReleaseType"):
                continue

            name_key = display_name.casefold()

            if name_key in seen_names:
                continue

            executable_path = self._extract_executable_path(
                entry.get("display_icon")
            )

            discovered.append(
                DiscoveredApplication(
                    display_name=display_name,
                    shortcut_path=None,
                    source="windows_registry",
                    launch_type="registry",
                    executable_path=executable_path,
                )
            )

            seen_names.add(name_key)

        return tuple(discovered)


    def discover(self) -> tuple[DiscoveredApplication, ...]:
        """Discover applications from shortcuts and installed-app entries."""

        discovered: list[DiscoveredApplication] = []
        seen_paths: set[str] = set()
        seen_names: set[str] = set()

        # Start Menu entries take precedence when names overlap.
        for directory in self._get_start_menu_directories():
            if not directory.is_dir():
                continue

            try:
                for shortcut in directory.rglob("*.lnk"):
                    try:
                        if not shortcut.is_file():
                            continue

                        resolved_path = shortcut.resolve()
                        display_name = shortcut.stem.strip()

                        if not display_name:
                            continue

                        path_key = str(resolved_path).casefold()
                        name_key = display_name.casefold()

                        if path_key in seen_paths or name_key in seen_names:
                            continue

                        discovered.append(
                            DiscoveredApplication(
                                display_name=display_name,
                                shortcut_path=resolved_path,
                                source="start_menu",
                                launch_type="shortcut",
                            )
                        )

                        seen_paths.add(path_key)
                        seen_names.add(name_key)

                    except (OSError, RuntimeError):
                        continue

            except OSError:
                continue

        # Add installed applications that were not already found.
        for application in self._discover_registry_applications():
            name_key = application.display_name.casefold()

            if name_key in seen_names:
                continue

            discovered.append(application)
            seen_names.add(name_key)

        return tuple(
            sorted(
                discovered,
                key=lambda item: item.display_name.casefold(),
            )
        )
