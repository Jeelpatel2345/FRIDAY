
import re
from dataclasses import dataclass, field
from typing import Mapping


ACTION_NAME_PATTERN = re.compile(
    r"^[a-z][a-z0-9_.-]{0,63}$"
)


@dataclass(frozen=True, slots=True)
class ActionRequest:
    """A validated request for an approved FRIDAY action."""

    action: str
    parameters: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.action, str):
            raise TypeError("Action name must be a string.")

        normalized_action = self.action.strip().lower()

        if not ACTION_NAME_PATTERN.fullmatch(normalized_action):
            raise ValueError("Invalid action name.")

        if not isinstance(self.parameters, Mapping):
            raise TypeError("Action parameters must be a mapping.")

        object.__setattr__(self, "action", normalized_action)
        object.__setattr__(
            self,
            "parameters",
            dict(self.parameters),
        )


@dataclass(frozen=True, slots=True)
class ActionResult:
    """The result returned after executing an approved action."""

    success: bool
    message: str
    data: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.success, bool):
            raise TypeError("Success must be a boolean.")

        if not isinstance(self.message, str):
            raise TypeError("Message must be a string.")

        if not isinstance(self.data, Mapping):
            raise TypeError("Result data must be a mapping.")

        object.__setattr__(self, "data", dict(self.data))
