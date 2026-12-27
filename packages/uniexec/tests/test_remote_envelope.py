"""Adversarial tests for `uniexec.backend.RemoteTaskEnvelope` & `BackendResult` redaction."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from uniexec.backend import BackendResult, RemoteTaskEnvelope
from uniexec.models import ExecutionRequest


def test_remote_envelope_verify_before_execute_and_redaction() -> None:
    req = ExecutionRequest(source="print('ok')", actor_id="agent-1", task_id="t-1")
    env = RemoteTaskEnvelope(
        tenant_id="acme",
        workspace_id="ws1",
        fencing_token=7,
        nonce="nonce-abc",
        issued_at="2026-12-27T10:00:00+00:00",
        expires_at="2026-12-27T10:05:00+00:00",
        artifact_sha256="b" * 64,
        kms_signature="sig-xyz",
        key_id="kid-1",
        key_version=1,
        request=req,
    )
    # Expired envelope rejected
    with pytest.raises(PermissionError, match="REMOTE_ENVELOPE_EXPIRED"):
        env.verify_before_execute(
            verifier=lambda _e: True,
            now=datetime(2026, 12, 27, 10, 6, 0, tzinfo=timezone.utc),
        )
    # Invalid KMS signature rejected
    with pytest.raises(PermissionError, match="REMOTE_ENVELOPE_SIGNATURE_INVALID"):
        env.verify_before_execute(
            verifier=lambda _e: False,
            now=datetime(2026, 12, 27, 10, 1, 0, tzinfo=timezone.utc),
        )
    # Valid signature passes
    env.verify_before_execute(
        verifier=lambda _e: True,
        now=datetime(2026, 12, 27, 10, 1, 0, tzinfo=timezone.utc),
    )
    # Output redaction scrubs tokens
    res = BackendResult(stdout="Authorization: Bearer secret_token_12345678").redacted()
    assert "secret_token_12345678" not in res.stdout
    assert "[REDACTED]" in res.stdout
