import pytest

from uniexec2.policy import ExecutionPolicy


@pytest.mark.parametrize("timeout", [0, -1, float("inf"), float("nan")])
def test_policy_rejects_non_positive_or_non_finite_timeout(timeout):
    with pytest.raises(ValueError):
        ExecutionPolicy(max_timeout_seconds=timeout)


@pytest.mark.parametrize("limit", [0, -1, True])
def test_policy_rejects_invalid_source_limits(limit):
    with pytest.raises(ValueError):
        ExecutionPolicy(max_source_bytes=limit)