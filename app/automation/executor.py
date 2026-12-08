
from app.automation.models import ActionRequest, ActionResult
from app.automation.registry import CommandRegistry


class CommandExecutor:
    """Execute only actions registered in the command registry."""

    def __init__(self, registry: CommandRegistry) -> None:
        self.registry = registry

    def execute(self, request: ActionRequest) -> ActionResult:
        if not isinstance(request, ActionRequest):
            raise TypeError(
                "Executor requires a valid ActionRequest."
            )

        handler = self.registry.get_handler(request.action)

        if handler is None:
            return ActionResult(
                success=False,
                message=(
                    f"Action '{request.action}' is not approved "
                    "or registered."
                ),
            )

        try:
            result = handler(request.parameters)

            if not isinstance(result, ActionResult):
                return ActionResult(
                    success=False,
                    message="Action handler returned an invalid result.",
                )

            return result

        except Exception:
            # Do not expose internal exception details to the user.
            return ActionResult(
                success=False,
                message="The requested action could not be completed.",
            )
