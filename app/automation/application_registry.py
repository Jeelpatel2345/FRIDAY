
import re
from dataclasses import dataclass


APP_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")


def normalize_alias(value: str) -> str:
    """Normalize an application name or alias."""
    if not isinstance(value, str):
        raise TypeError("Application alias must be a string.")

    return " ".join(value.strip().casefold().split())


@dataclass(frozen=True, slots=True)
class ApplicationDefinition:
    """Describe an application FRIDAY can recognize."""

    app_id: str
    display_name: str
    aliases: tuple[str, ...] = ()
    executable_hint: str | None = None
    website_url: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.app_id, str):
            raise TypeError("Application ID must be a string.")

        app_id = self.app_id.strip().lower()

        if not APP_ID_PATTERN.fullmatch(app_id):
            raise ValueError("Invalid application ID.")

        if not isinstance(self.display_name, str):
            raise TypeError("Display name must be a string.")

        display_name = self.display_name.strip()

        if not display_name:
            raise ValueError("Display name cannot be empty.")

        if not isinstance(self.aliases, (tuple, list)):
            raise TypeError("Aliases must be a tuple or list.")

        normalized_aliases = []

        for alias in self.aliases:
            normalized = normalize_alias(alias)

            if not normalized:
                raise ValueError("Application aliases cannot be empty.")

            if normalized not in normalized_aliases:
                normalized_aliases.append(normalized)

        executable_hint = self.executable_hint

        if executable_hint is not None:
            if not isinstance(executable_hint, str):
                raise TypeError("Executable hint must be a string.")

            executable_hint = executable_hint.strip()

            if not executable_hint:
                raise ValueError("Executable hint cannot be empty.")

            # Store executable names only, not arbitrary commands or paths.
            if (
                "/" in executable_hint
                or "\\" in executable_hint
                or executable_hint in {".", ".."}
            ):
                raise ValueError(
                    "Executable hint must be a filename, not a path."
                )

        website_url = self.website_url

        if website_url is not None:
            if not isinstance(website_url, str):
                raise TypeError("Website URL must be a string.")

            website_url = website_url.strip()

            if not website_url.startswith("https://"):
                raise ValueError("Website URL must use HTTPS.")

        object.__setattr__(self, "app_id", app_id)
        object.__setattr__(self, "display_name", display_name)
        object.__setattr__(self, "aliases", tuple(normalized_aliases))
        object.__setattr__(self, "executable_hint", executable_hint)
        object.__setattr__(self, "website_url", website_url)


class ApplicationRegistry:
    """Register applications and resolve their aliases."""

    def __init__(self) -> None:
        self._applications: dict[str, ApplicationDefinition] = {}
        self._aliases: dict[str, str] = {}

    def register(self, application: ApplicationDefinition) -> None:
        if not isinstance(application, ApplicationDefinition):
            raise TypeError(
                "Expected an ApplicationDefinition instance."
            )

        if application.app_id in self._applications:
            raise ValueError(
                f"Application '{application.app_id}' is already registered."
            )

        names = (
            application.display_name,
            *application.aliases,
        )

        normalized_names = [normalize_alias(name) for name in names]

        for name in normalized_names:
            if not name:
                raise ValueError("Application name cannot be empty.")

            if name in self._aliases:
                raise ValueError(
                    f"Application name or alias '{name}' "
                    "is already registered."
                )

        self._applications[application.app_id] = application

        for name in normalized_names:
            self._aliases[name] = application.app_id

    def resolve(self, name: str) -> ApplicationDefinition | None:
        """Find an application by its ID, display name or alias."""
        if not isinstance(name, str):
            return None

        normalized = normalize_alias(name)

        app_id = self._aliases.get(normalized)

        if app_id is None:
            app_id = normalized

        return self._applications.get(app_id)

    def get(self, app_id: str) -> ApplicationDefinition | None:
        if not isinstance(app_id, str):
            return None

        return self._applications.get(app_id.strip().lower())

    def unregister(self, app_id: str) -> bool:
        if not isinstance(app_id, str):
            return False

        app_id = app_id.strip().lower()
        application = self._applications.pop(app_id, None)

        if application is None:
            return False

        names = (
            application.display_name,
            *application.aliases,
        )

        for name in names:
            self._aliases.pop(normalize_alias(name), None)

        return True

    def list_applications(self) -> tuple[ApplicationDefinition, ...]:
        return tuple(
            self._applications[key]
            for key in sorted(self._applications)
        )
