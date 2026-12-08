
import pytest

from app.automation.models import ActionRequest, ActionResult


def test_action_request_rejects_non_string_action():
    with pytest.raises(TypeError, match="Action name must be a string."):
        ActionRequest(action=123)


def test_action_request_rejects_invalid_action_name():
    with pytest.raises(ValueError, match="Invalid action name."):
        ActionRequest(action="Invalid Action!")


def test_action_request_rejects_non_mapping_parameters():
    with pytest.raises(
        TypeError,
        match="Action parameters must be a mapping.",
    ):
        ActionRequest(action="application.open", parameters=[])


def test_action_request_normalizes_action_and_copies_parameters():
    parameters = {"app_id": "chrome"}

    request = ActionRequest(
        action="  APPLICATION.OPEN  ",
        parameters=parameters,
    )

    parameters["app_id"] = "firefox"

    assert request.action == "application.open"
    assert request.parameters == {"app_id": "chrome"}


def test_action_result_rejects_non_boolean_success():
    with pytest.raises(TypeError, match="Success must be a boolean."):
        ActionResult(success=1, message="Completed")


def test_action_result_rejects_non_string_message():
    with pytest.raises(TypeError, match="Message must be a string."):
        ActionResult(success=True, message=123)


def test_action_result_rejects_non_mapping_data():
    with pytest.raises(
        TypeError,
        match="Result data must be a mapping.",
    ):
        ActionResult(success=True, message="Completed", data=[])


def test_action_result_copies_data():
    data = {"status": "completed"}

    result = ActionResult(
        success=True,
        message="Completed",
        data=data,
    )

    data["status"] = "failed"

    assert result.data == {"status": "completed"}
