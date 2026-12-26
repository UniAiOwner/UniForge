"""P6-WS02: Normalized cross-pillar integration error taxonomy."""

from __future__ import annotations

from enum import Enum


class IntegrationErrorCode(str, Enum):
    """Canonical error codes preserving origin without hiding root causes."""

    ADAPTER_UNAVAILABLE = "ADAPTER_UNAVAILABLE"
    CAPABILITY_UNSUPPORTED = "CAPABILITY_UNSUPPORTED"
    AUTHORIZATION_DENIED = "AUTHORIZATION_DENIED"
    POLICY_REJECTED = "POLICY_REJECTED"
    CONTRACT_INVALID = "CONTRACT_INVALID"
    TARGET_UNAVAILABLE = "TARGET_UNAVAILABLE"
    EXECUTION_FAILED = "EXECUTION_FAILED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    APPROVAL_REJECTED = "APPROVAL_REJECTED"
    TIMEOUT = "TIMEOUT"
    RATE_LIMITED = "RATE_LIMITED"
    INTEGRITY_FAILURE = "INTEGRITY_FAILURE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


NON_RETRYABLE_ERRORS: frozenset[IntegrationErrorCode] = frozenset(
    {
        IntegrationErrorCode.AUTHORIZATION_DENIED,
        IntegrationErrorCode.POLICY_REJECTED,
        IntegrationErrorCode.CONTRACT_INVALID,
        IntegrationErrorCode.CAPABILITY_UNSUPPORTED,
        IntegrationErrorCode.APPROVAL_REQUIRED,
        IntegrationErrorCode.APPROVAL_REJECTED,
        IntegrationErrorCode.INTEGRITY_FAILURE,
    }
)


def is_retryable_error(code: IntegrationErrorCode) -> bool:
    """Never retry authorization, policy, contract, approval, or integrity failures."""
    return code not in NON_RETRYABLE_ERRORS
