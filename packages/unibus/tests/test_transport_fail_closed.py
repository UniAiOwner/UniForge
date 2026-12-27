"""Negative security & fail-closed tests for `unibus.transport`."""

from __future__ import annotations

import pytest

from unibus.transport import (
    DistributedEnvelope,
    TransportUnavailableError,
    UnprovisionedBusTransport,
    build_tenant_subject,
    redact_transport_url,
    validate_transport_url,
)


def test_transport_fail_closed_tls_and_subject_isolation() -> None:
    # Unconfigured transport fails closed
    t = UnprovisionedBusTransport(transport_url="")
    with pytest.raises(TransportUnavailableError, match="UNPROVISIONED"):
        t.ack("msg-1")

    # Cleartext nats:// with credentials is rejected and credentials redacted
    with pytest.raises(TransportUnavailableError) as excinfo:
        validate_transport_url("nats://user:supersecret@broker.internal:4222")
    assert "supersecret" not in str(excinfo.value)
    assert "[REDACTED]" in redact_transport_url("nats://user:supersecret@broker.internal:4222")

    # Wildcard and cross-tenant channels rejected
    assert build_tenant_subject("acme", "ws1", "tasks.exec") == "uniforge.acme.ws1.tasks.exec"
    for bad in ("*", "tasks.>", "tasks..exec", "../escape"):
        with pytest.raises(ValueError):
            build_tenant_subject("acme", "ws1", bad)

    # Valid envelope passes construction, but UnprovisionedBusTransport still fails closed
    env = DistributedEnvelope(
        tenant_id="acme",
        workspace_id="ws1",
        channel="tasks.exec",
        payload_sha256="a" * 64,
        idempotency_key="idem-1",
        nonce="nonce-1",
        issued_at="2026-12-27T10:00:00+00:00",
        expires_at="2026-12-27T10:05:00+00:00",
        kms_signature="sig-1",
        key_id="kid-1",
        key_version=1,
    )
    with pytest.raises(TransportUnavailableError):
        t.publish(env)
