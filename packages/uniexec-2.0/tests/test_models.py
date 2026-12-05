from dataclasses import FrozenInstanceError

import pytest

from uniexec2.models import ExecutionRequest


def test_execution_request_is_immutable():
    request = ExecutionRequest(source="pass", actor_id="agent", task_id="task")
    with pytest.raises(FrozenInstanceError):
        request.source = "changed"