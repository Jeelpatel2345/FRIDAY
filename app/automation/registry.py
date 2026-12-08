
from collections.abc import Callable, Mapping

from app.automation.models import ActionResult


ActionHandler = Callable[
    [Mapping[str, object]],
    ActionResult,
]


class CommandRegistry:
    """Store and manage approved FRIDAY action handlers."""

    def __init__(self) -> None:
        self._handlers: dict[str, ActionHandler] = {}

    def register(
        self,
        action: str,
        handler: ActionHandler,
    ) -> None:
        if not isinstance(action, str) or not action.strip():
            raise ValueError("Action name cannot be empty.")

        if not callable(handler):
            raise TypeError("Action handler must be callable.")

        action = action.strip().lower()

        # Validate action names using ActionRequest.
        from app.automation.models import ActionRequest

        ActionRequest(action=action)

        if action in self._handlers:
            raise ValueError(
                f"Action '{action}' is already registered."
            )

        self._handlers[action] = handler

    def unregister(self, action: str) -> bool:
        if not isinstance(action, str):
            raise TypeError("Action name must be a string.")

        action = action.strip().lower()

        if action not in self._handlers:
            return False

        del self._handlers[action]
        return True

    def get_handler(
        self,
        action: str,
    ) -> ActionHandler | None:
        if not isinstance(action, str):
            return None

        return self._handlers.get(action.strip().lower())

    def is_registered(self, action: str) -> bool:
        return self.get_handler(action) is not None

    def list_actions(self) -> tuple[str, ...]:
        return tuple(sorted(self._handlers))
