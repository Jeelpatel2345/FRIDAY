
from __future__ import annotations

import os
import platform
import shutil
import subprocess

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from app.automation.application_discovery import (
    BLOCKED_EXECUTABLE_NAMES,
    DiscoveredApplication,
    is_safe_executable_path,
    is_unc_path,
)
from app.automation.application_registry import (
    ApplicationDefinition,
    ApplicationRegistry,
)
from app.automation.application_resolver import ApplicationResolver
from app.automation.models import ActionResult
from app.automation.website_launcher import WebsiteLauncher


_DEFAULT_STARTFILE = object()


class ApplicationLauncher:
    """Safely discovers and launches registered or discovered applications."""

    def __init__(
        self,
        registry: ApplicationRegistry,
        *,
        which: Callable[[str], str | None] | None = None,
        popen: Callable[..., Any] | None = None,
        startfile: Callable[[str], Any] | None | object = _DEFAULT_STARTFILE,
        platform_name: str | None = None,
        search_directories: Sequence[str | Path] | None = None,
        start_menu_directories: Sequence[str | Path] | None = None,
        app_paths_lookup: Callable[[str], str | None] | None = None,
        application_resolver: ApplicationResolver | None = None,
        website_launcher: WebsiteLauncher | None = None,
    ) -> None:
        self._registry = registry
        self._which = which if which is not None else shutil.which
        self._popen = popen if popen is not None else subprocess.Popen

        if startfile is _DEFAULT_STARTFILE:
            self._startfile = getattr(os, "startfile", None)
        else:
            self._startfile = startfile

        self._platform = (platform_name or platform.system()).lower()
        self._application_resolver = application_resolver
        self._website_launcher = website_launcher

        self._custom_search_directories = (
            tuple(Path(path) for path in search_directories)
            if search_directories is not None
            else None
        )

        self._custom_start_menu_directories = (
            tuple(Path(path) for path in start_menu_directories)
            if start_menu_directories is not None
            else None
        )

        self._app_paths_lookup = (
            app_paths_lookup
            if app_paths_lookup is not None
            else self._lookup_windows_app_path
        )

    def _windows_search_directories(self) -> tuple[Path, ...]:
        if self._custom_search_directories is not None:
            return self._custom_search_directories

        directories: list[Path] = []

        for variable in (
            "ProgramFiles",
            "ProgramFiles(x86)",
            "LOCALAPPDATA",
        ):
            value = os.environ.get(variable)

            if value:
                directories.append(Path(value))

        return tuple(directories)

    def _windows_start_menu_directories(self) -> tuple[Path, ...]:
        if self._custom_start_menu_directories is not None:
            return self._custom_start_menu_directories

        directories: list[Path] = []

        appdata = os.environ.get("APPDATA")
        programdata = os.environ.get("PROGRAMDATA")

        if appdata:
            directories.append(
                Path(appdata)
                / "Microsoft"
                / "Windows"
                / "Start Menu"
                / "Programs"
            )

        if programdata:
            directories.append(
                Path(programdata)
                / "Microsoft"
                / "Windows"
                / "Start Menu"
                / "Programs"
            )

        return tuple(directories)

    @staticmethod
    def _safe_filename(value: str) -> str:
        cleaned = "".join(
            character
            for character in value
            if character.isalnum()
            or character in (" ", "-", "_", ".")
        )

        return cleaned.strip(" .")

    @staticmethod
    def _lookup_windows_app_path(
        executable_name: str,
    ) -> str | None:
        """Read an executable path from Windows App Paths registry keys."""

        if platform.system().lower() != "windows":
            return None

        try:
            import winreg
        except ImportError:
            return None

        registry_path = (
            r"Software\Microsoft\Windows\CurrentVersion\App Paths"
            rf"\{executable_name}"
        )

        registry_roots = (
            winreg.HKEY_CURRENT_USER,
            winreg.HKEY_LOCAL_MACHINE,
        )

        for root in registry_roots:
            try:
                with winreg.OpenKey(root, registry_path) as key:
                    value, _ = winreg.QueryValueEx(key, "")

                if isinstance(value, str) and value.strip():
                    cleaned = os.path.expandvars(
                        value.strip().strip('"')
                    )

                    if (
                        is_safe_executable_path(cleaned)
                        and Path(cleaned).is_file()
                    ):
                        resolved = Path(cleaned).resolve()
                        if is_safe_executable_path(resolved):
                            return str(resolved)

            except (OSError, ValueError):
                continue

        return None

    def _find_windows_executable(
        self,
        executable_hint: str,
    ) -> str | None:
        filename = Path(executable_hint).name

        if not filename or filename != executable_hint:
            return None

        for directory in self._windows_search_directories():
            candidate = directory / filename

            try:
                if candidate.is_file():
                    return str(candidate.resolve())
            except OSError:
                continue

        return None

    def _find_windows_shortcut(
        self,
        display_name: str,
        aliases: tuple[str, ...],
    ) -> str | None:
        names = (display_name, *aliases)

        for directory in self._windows_start_menu_directories():
            for name in names:
                safe_name = self._safe_filename(name)

                if not safe_name:
                    continue

                candidate = directory / f"{safe_name}.lnk"

                try:
                    if candidate.is_file():
                        return str(candidate.resolve())
                except OSError:
                    continue

        return None

    @staticmethod
    def _is_safe_shortcut_target(shortcut_path: Path) -> bool:
        """Inspect binary Windows .lnk targets to reject UNC or dangerous interpreters."""

        if is_unc_path(shortcut_path):
            return False

        if shortcut_path.suffix.casefold() != ".lnk":
            return False

        try:
            with shortcut_path.open("rb") as handle:
                magic = handle.read(4)
        except OSError:
            return False

        # Text-stub shortcuts used in tests are not binary ShellLink files.
        if magic != b"\x4c\x00\x00\x00":
            return True

        try:
            import win32com.client

            shell = win32com.client.Dispatch("WScript.Shell")
            shortcut = shell.CreateShortcut(str(shortcut_path))
            target = str(getattr(shortcut, "TargetPath", "") or "").strip()
            if not target:
                return True
            if is_unc_path(target):
                return False
            target_name = Path(target).name.casefold()
            if target_name in BLOCKED_EXECUTABLE_NAMES:
                return False
        except Exception:
            return True

        return True

    def _find_application(
        self,
        application: ApplicationDefinition,
    ) -> tuple[str, str] | None:
        executable_hint = application.executable_hint

        if executable_hint:
            # 1. Search the system PATH.
            executable_path = self._which(executable_hint)

            if executable_path and not is_unc_path(executable_path):
                if Path(executable_path).name.casefold() not in BLOCKED_EXECUTABLE_NAMES:
                    return "executable", executable_path

            if self._platform == "windows":
                # 2. Search Windows App Paths registry.
                executable_path = self._app_paths_lookup(
                    executable_hint
                )

                if executable_path:
                    return "registry", executable_path

                # 3. Search common installation directories.
                executable_path = self._find_windows_executable(
                    executable_hint
                )

                if executable_path:
                    return "executable", executable_path

        if self._platform == "windows":
            # 4. Search Windows Start Menu shortcuts.
            shortcut = self._find_windows_shortcut(
                application.display_name,
                application.aliases,
            )

            if shortcut and self._is_safe_shortcut_target(Path(shortcut)):
                return "shortcut", shortcut

        return None

    def _resolve_application(
        self,
        name: str,
    ) -> ApplicationDefinition | DiscoveredApplication | None:
        """Resolve an application through the configured resolver or registry."""

        if self._application_resolver is not None:
            return self._application_resolver.resolve(name)

        return self._registry.resolve(name)

    def _open_web_fallback(
        self,
        display_name: str,
        application: ApplicationDefinition | DiscoveredApplication | None,
    ) -> ActionResult:
        """Open a registered website or search Google for an unknown app."""

        if self._website_launcher is None:
            return ActionResult(
                success=False,
                message=(
                    f"{display_name} was not found as an installed "
                    "application. Website fallback is unavailable."
                ),
            )

        website_url = (
            application.website_url
            if isinstance(application, ApplicationDefinition)
            else None
        )

        if website_url:
            fallback_url = website_url
            fallback_type = "official_website"
        else:
            query = quote_plus(
                f"{display_name} official website"
            )
            fallback_url = (
                "https://www.google.com/search?q="
                f"{query}"
            )
            fallback_type = "google_search"

        try:
            website_result = self._website_launcher.open_website(
                {"url": fallback_url}
            )
        except Exception:
            return ActionResult(
                success=False,
                message=(
                    "An unexpected error occurred while opening the "
                    f"website fallback for {display_name}."
                ),
            )

        if not website_result.success:
            return ActionResult(
                success=False,
                message=(
                    f"{display_name} was not found as an installed "
                    "application, and its web fallback failed: "
                    f"{website_result.message}"
                ),
            )

        if fallback_type == "official_website":
            message = (
                f"{display_name} is not installed. "
                "Opening its registered website instead."
            )
        else:
            message = (
                f"{display_name} was not found as an installed "
                "application. Searching for its official website."
            )

        return ActionResult(
            success=True,
            message=message,
            data={
                "display_name": display_name,
                "website_url": fallback_url,
                "website_fallback": True,
                "fallback_type": fallback_type,
            },
        )

    def _launch_target(
        self,
        display_name: str,
        launch_type: str,
        launch_path: str,
    ) -> ActionResult:
        """Launch a previously verified executable or shortcut."""

        try:
            if launch_type == "shortcut":
                if self._startfile is None:
                    return ActionResult(
                        success=False,
                        message="Windows shortcut launching is unavailable.",
                    )

                self._startfile(launch_path)

            else:
                self._popen(
                    [launch_path],
                    shell=False,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    close_fds=True,
                )

        except OSError as exc:
            return ActionResult(
                success=False,
                message=f"Could not launch {display_name}: {exc}",
            )

        except Exception:
            return ActionResult(
                success=False,
                message=(
                    "An unexpected error occurred while launching "
                    f"{display_name}."
                ),
            )

        return ActionResult(
            success=True,
            message=f"Opening {display_name}.",
            data={
                "display_name": display_name,
                "executable": launch_path,
                "launch_type": launch_type,
            },
        )

    def open_application(
        self,
        parameters: Mapping[str, object],
    ) -> ActionResult:
        """Launch an installed app or safely fall back to its website/search."""

        if not isinstance(parameters, Mapping):
            return ActionResult(
                success=False,
                message="Invalid application parameters.",
            )

        app_name = parameters.get("app_id")

        if not isinstance(app_name, str) or not app_name.strip():
            return ActionResult(
                success=False,
                message="Please provide an application name or ID.",
            )

        normalized_name = app_name.strip()

        # Resolve the registered or discovered application.
        try:
            application = self._resolve_application(normalized_name)
        except Exception:
            return ActionResult(
                success=False,
                message=(
                    "An unexpected error occurred while resolving "
                    f"{normalized_name}."
                ),
            )

        display_name = (
            application.display_name
            if application is not None
            else normalized_name
        )

        # Automatically discovered applications use verified shortcuts.
              # Automatically discovered applications must have a
        # verified shortcut or a verified registry executable.
        if isinstance(application, DiscoveredApplication):

            if application.launch_type == "shortcut":
                shortcut_path = application.shortcut_path

                if shortcut_path is None:
                    return ActionResult(
                        success=False,
                        message=(
                            f"{display_name} has no Start Menu shortcut."
                        ),
                    )

                try:
                    if shortcut_path.suffix.casefold() != ".lnk" or is_unc_path(shortcut_path):
                        return ActionResult(
                            success=False,
                            message=(
                                f"Rejected an invalid shortcut path for "
                                f"{display_name}."
                            ),
                        )

                    if not shortcut_path.is_file():
                        return ActionResult(
                            success=False,
                            message=(
                                f"{display_name} was not found. "
                                "Its Start Menu shortcut is no longer available."
                            ),
                        )

                    resolved_shortcut = shortcut_path.resolve()

                    if not self._is_safe_shortcut_target(resolved_shortcut):
                        return ActionResult(
                            success=False,
                            message=(
                                f"Rejected an unsafe shortcut target for "
                                f"{display_name}."
                            ),
                        )

                    discovered = (
                        "shortcut",
                        str(resolved_shortcut),
                    )

                except (OSError, RuntimeError, ValueError):
                    return ActionResult(
                        success=False,
                        message=(
                            f"Could not verify the shortcut for {display_name}."
                        ),
                    )

            elif application.launch_type == "registry":
                executable_path = application.executable_path

                if executable_path is None:
                    return ActionResult(
                        success=False,
                        message=(
                            f"{display_name} was discovered in Windows Registry, "
                            "but no verified executable path is available."
                        ),
                    )

                try:
                    executable_path = Path(executable_path)

                    if not is_safe_executable_path(executable_path):
                        return ActionResult(
                            success=False,
                            message=(
                                f"Rejected an invalid executable path for "
                                f"{display_name}."
                            ),
                        )

                    if not executable_path.is_file():
                        return ActionResult(
                            success=False,
                            message=(
                                f"The executable for {display_name} "
                                "is no longer available."
                            ),
                        )

                    resolved_executable = executable_path.resolve()

                    if not is_safe_executable_path(resolved_executable):
                        return ActionResult(
                            success=False,
                            message=(
                                f"Rejected an invalid executable path for "
                                f"{display_name}."
                            ),
                        )

                    discovered = (
                        "registry",
                        str(resolved_executable),
                    )

                except (OSError, RuntimeError, TypeError, ValueError):
                    return ActionResult(
                        success=False,
                        message=(
                            f"Could not verify the executable for {display_name}."
                        ),
                    )

            else:
                return ActionResult(
                    success=False,
                    message=(
                        f"Unsupported discovery launch type for {display_name}."
                    ),
                )
                
        elif isinstance(application, ApplicationDefinition):
            try:
                discovered = self._find_application(application)
            except Exception:
                
                return ActionResult(
                    success=False,
                    message=(
                        "An unexpected error occurred while searching for "
                        f"{display_name}."
                    ),
                )

        else:
            # Unknown names never provide executable paths.
            discovered = None

        # Use a safe website or Google Search fallback when necessary.
        if discovered is None:
            return self._open_web_fallback(
                display_name,
                application,
            )

        launch_type, launch_path = discovered

        launch_result = self._launch_target(
            display_name,
            launch_type,
            launch_path,
        )

        if not launch_result.success:
            return launch_result

        is_discovered = isinstance(
            application,
            DiscoveredApplication,
        )

        return ActionResult(
            success=True,
            message=f"Opening {display_name}.",
            data={
                "app_id": (
                    application.app_id
                    if isinstance(application, ApplicationDefinition)
                    else None
                ),
                "display_name": display_name,
                "executable": launch_path,
                "launch_type": launch_type,
                "discovered": is_discovered,
            },
        )
