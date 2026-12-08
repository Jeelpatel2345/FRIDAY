
import pytest

from app.automation import (
    ActionRequest,
    ActionResult,
    CommandExecutor,
    CommandRegistry,
)


def create_test_registry():
    registry = CommandRegistry()

    def test_handler(parameters):
        return ActionResult(
            success=True,
            message="Test action completed.",
        )

    registry.register("test.run", test_handler)

    return registry


def test_action_request_creation():
    request = ActionRequest(
        action="test.run",
        parameters={"value": "FRIDAY"},
    )

    assert request.action == "test.run"
    assert request.parameters["value"] == "FRIDAY"


def test_action_name_normalization():
    request = ActionRequest(action=" TEST.RUN ")

    assert request.action == "test.run"


def test_invalid_action_name():
    with pytest.raises(ValueError):
        ActionRequest(action="invalid action")


def test_registry_registration():
    registry = create_test_registry()

    assert registry.is_registered("test.run")


def test_registry_rejects_duplicate_action():
    registry = create_test_registry()

    with pytest.raises(ValueError):
        registry.register(
            "test.run",
            lambda parameters: ActionResult(
                success=True,
                message="Duplicate",
            ),
        )


def test_registry_lists_actions():
    registry = create_test_registry()

    assert registry.list_actions() == ("test.run",)


def test_registry_unregister():
    registry = create_test_registry()

    assert registry.unregister("test.run") is True
    assert registry.is_registered("test.run") is False


def test_executor_runs_registered_action():
    registry = create_test_registry()
    executor = CommandExecutor(registry)

    result = executor.execute(
        ActionRequest(action="test.run")
    )

    assert result.success is True
    assert result.message == "Test action completed."


def test_executor_rejects_unregistered_action():
    registry = CommandRegistry()
    executor = CommandExecutor(registry)

    result = executor.execute(
        ActionRequest(action="system.unknown")
    )

    assert result.success is False
    assert "not approved" in result.message


def test_executor_handles_handler_exception():
    registry = CommandRegistry()

    def failing_handler(parameters):
        raise RuntimeError("Internal secret information")

    registry.register("test.fail", failing_handler)

    executor = CommandExecutor(registry)

    result = executor.execute(
        ActionRequest(action="test.fail")
    )

    assert result.success is False
    assert "Internal secret information" not in result.message


def test_executor_rejects_invalid_handler_result():
    registry = CommandRegistry()

    registry.register(
        "test.invalid",
        lambda parameters: "Not an ActionResult",
    )

    executor = CommandExecutor(registry)

    result = executor.execute(
        ActionRequest(action="test.invalid")
    )

    assert result.success is False


def test_executor_rejects_invalid_request():
    registry = CommandRegistry()
    executor = CommandExecutor(registry)

    with pytest.raises(TypeError):
        executor.execute("test.run")


def test_action_result_validation():
    with pytest.raises(TypeError):
        ActionResult(
            success="yes",
            message="Invalid result",
        )
