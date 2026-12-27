"""Negative security & fail-closed tests for `unigov.kms`."""

from __future__ import annotations

import pytest

from unigov.kms import (
    KmsStatus,
    KmsUnprovisionedError,
    UnprovisionedKmsKeyProvider,
    build_kms_aad,
)
from unigov.tenancy import TenantContext


def test_unprovisioned_kms_fails_closed_on_all_ops() -> None:
    kms = UnprovisionedKmsKeyProvider()
    tenant = TenantContext(tenant_id="acme_01", workspace_id="ws-1")
    assert kms.key_status() == KmsStatus.UNPROVISIONED

    with pytest.raises(KmsUnprovisionedError, match="UNPROVISIONED"):
        kms.sign_digest("a" * 64, tenant=tenant, domain="task.envelope")

    with pytest.raises(KmsUnprovisionedError, match="UNPROVISIONED"):
        kms.verify_signature(
            "a" * 64,
            "sig",
            tenant=tenant,
            domain="task.envelope",
            key_id="kid-1",
            key_version=1,
        )

    aad1 = build_kms_aad(tenant, domain="task.envelope", key_id="kid-1", key_version=1)
    aad2 = build_kms_aad(
        TenantContext(tenant_id="other_02", workspace_id="ws-1"),
        domain="task.envelope",
        key_id="kid-1",
        key_version=1,
    )
    assert aad1 != aad2
