"""
UV-C4 Production Attestation, Trust Registry, Key Lifecycle & Replay Tests.
(Uses isolated ephemeral test keys; never provisions or touches real production keys.)
"""

from __future__ import annotations

import concurrent.futures
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from univerify.evidence.artifact_identity import compute_artifact_identity_from_code
from univerify.evidence.attestation import sign_manifest
from univerify.evidence.independent_verifier import IndependentAttestationVerifier
from univerify.evidence.key_provider import (
    AttestationAuditLogger,
    KeyStorageError,
    RestrictedFileKeyProvider,
    sanitize_audit_text,
)
from univerify.evidence.manifest import EvidenceManifest
from univerify.evidence.replay_store import SqliteReplayStore
from univerify.evidence.trust_registry import (
    TrustKeyRegistry,
    TrustedKeyEntry,
    compute_public_key_fingerprint,
)


def _make_manifest(code: str = "def add(a: int, b: int) -> int:\n    return a + b\n") -> EvidenceManifest:
    art = compute_artifact_identity_from_code(code, filename="calc.py")
    m = EvidenceManifest(
        verification_id="v-c4-1",
        correlation_id="corr-c4-1",
        artifact_identity=art,
        original_digest=art.artifact_sha256,
        tested_digest=art.artifact_sha256,
        final_digest=art.artifact_sha256,
        decision="PASS",
    )
    m.manifest_digest = m.compute_digest()
    return m


def _make_key_entry(key_id: str, pub_pem: str, *, signer_id: str = "univerify-test-signer", status: str = "ACTIVE") -> TrustedKeyEntry:
    now = datetime.now(timezone.utc)
    return TrustedKeyEntry(
        key_id=key_id,
        signer_id=signer_id,
        public_key_pem=pub_pem,
        public_key_fingerprint=compute_public_key_fingerprint(pub_pem),
        not_before=(now - timedelta(minutes=5)).isoformat(),
        expires_at=(now + timedelta(hours=24)).isoformat(),
        status=status,  # type: ignore[arg-type]
    )


def test_c4_canonical_sign_and_independent_verify_pass(tmp_path: Path) -> None:
    priv, pub_pem = RestrictedFileKeyProvider.generate_keypair()
    reg = TrustKeyRegistry()
    reg.register_key(_make_key_entry("k1", pub_pem))
    replay = SqliteReplayStore(tmp_path / "replay.db")
    audit = AttestationAuditLogger()

    manifest = _make_manifest()
    att = sign_manifest(manifest, signer_id="univerify-test-signer", key_id="k1", private_key=priv)

    verifier = IndependentAttestationVerifier(registry=reg, replay_store=replay, audit_logger=audit)
    status, errs = verifier.verify(manifest, att, expected_artifact_digest=manifest.artifact_identity.artifact_sha256)
    assert status == "PASS"
    assert errs == []
    assert audit.metrics["VERIFICATION_PASSED:PASS"] == 1


def test_c4_tampering_envelope_expiry_or_manifest_fails_invalid(tmp_path: Path) -> None:
    priv, pub_pem = RestrictedFileKeyProvider.generate_keypair()
    reg = TrustKeyRegistry()
    reg.register_key(_make_key_entry("k1", pub_pem))
    replay = SqliteReplayStore(tmp_path / "replay.db")
    verifier = IndependentAttestationVerifier(registry=reg, replay_store=replay)

    manifest = _make_manifest()
    att = sign_manifest(manifest, signer_id="univerify-test-signer", key_id="k1", private_key=priv)

    # Tamper expires_at (v2 canonical payload must catch this!)
    tampered_exp = att.model_copy(
        update={"expires_at": (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()}
    )
    status, _ = verifier.verify(manifest, tampered_exp)
    assert status == "INVALID"

    # Tamper artifact digest expectation
    status_art, _ = verifier.verify(manifest, att, expected_artifact_digest="0" * 64)
    assert status_art == "INVALID"


def test_c4_registry_unknown_duplicate_substitution_and_integrity(tmp_path: Path) -> None:
    _, pub1 = RestrictedFileKeyProvider.generate_keypair()
    _, pub2 = RestrictedFileKeyProvider.generate_keypair()
    reg = TrustKeyRegistry()
    reg.register_key(_make_key_entry("k1", pub1))

    with pytest.raises(ValueError, match="DUPLICATE_KEY_ID"):
        reg.register_key(_make_key_entry("k1", pub1))

    with pytest.raises(ValueError, match="KEY_SUBSTITUTION_REJECTED"):
        reg.register_key(_make_key_entry("k1", pub2))

    reg_file = tmp_path / "registry.json"
    reg.save(reg_file)
    loaded = TrustKeyRegistry.load(reg_file)
    assert loaded.compute_registry_digest() == reg.compute_registry_digest()

    # Tamper registry file
    doc = json.loads(reg_file.read_text(encoding="utf-8"))
    doc["keys"]["k1"]["signer_id"] = "attacker"
    reg_file.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="TRUST_REGISTRY_INTEGRITY_FAILED"):
        TrustKeyRegistry.load(reg_file)


def test_c4_key_rotation_revocation_expiry_and_compromise_recovery(tmp_path: Path) -> None:
    priv1, pub1 = RestrictedFileKeyProvider.generate_keypair()
    priv2, pub2 = RestrictedFileKeyProvider.generate_keypair()
    reg = TrustKeyRegistry()
    reg.register_key(_make_key_entry("k1", pub1))
    replay = SqliteReplayStore(tmp_path / "replay.db")
    verifier = IndependentAttestationVerifier(registry=reg, replay_store=replay)

    manifest = _make_manifest()
    att_old = sign_manifest(manifest, signer_id="univerify-test-signer", key_id="k1", private_key=priv1)

    # Rotate k1 -> k2: historical signature from k1 remains verifiable
    reg.rotate_key("k1", _make_key_entry("k2", pub2, status="REGISTERED"))
    st_hist, _ = verifier.verify(manifest, att_old, allow_historical_rotated=True)
    assert st_hist == "PASS"

    # Revoke compromised k2 and rotate to k3
    reg.revoke_key("k2", reason="COMPROMISE_DRILL")
    att_revoked = sign_manifest(manifest, signer_id="univerify-test-signer", key_id="k2", private_key=priv2)
    st_rev, errs_rev = verifier.verify(manifest, att_revoked)
    assert st_rev == "INVALID"
    assert any("KEY_REVOKED" in e for e in errs_rev)

    priv3, pub3 = RestrictedFileKeyProvider.generate_keypair()
    reg.register_key(_make_key_entry("k3", pub3))
    att_new = sign_manifest(manifest, signer_id="univerify-test-signer", key_id="k3", private_key=priv3)
    st_new, _ = verifier.verify(manifest, att_new)
    assert st_new == "PASS"

    # Expired attestation rejected
    att_exp = sign_manifest(manifest, signer_id="univerify-test-signer", key_id="k3", private_key=priv3, ttl_seconds=-120)
    st_exp, errs_exp = verifier.verify(manifest, att_exp)
    assert st_exp == "INVALID"
    assert "ATTESTATION_EXPIRED" in errs_exp


def test_c4_persistent_replay_across_restart_and_concurrency(tmp_path: Path) -> None:
    priv, pub_pem = RestrictedFileKeyProvider.generate_keypair()
    reg = TrustKeyRegistry()
    reg.register_key(_make_key_entry("k1", pub_pem))
    db_path = tmp_path / "replay.db"

    manifest = _make_manifest()
    att = sign_manifest(manifest, signer_id="univerify-test-signer", key_id="k1", private_key=priv)

    # Instance 1 verifies & persists nonce
    v1 = IndependentAttestationVerifier(registry=reg, replay_store=SqliteReplayStore(db_path))
    st1, _ = v1.verify(manifest, att)
    assert st1 == "PASS"

    # Simulated restart: Instance 2 opens same SQLite WAL store -> replay rejected
    v2 = IndependentAttestationVerifier(registry=reg, replay_store=SqliteReplayStore(db_path))
    st2, errs2 = v2.verify(manifest, att)
    assert st2 == "INVALID"
    assert any("REPLAY_DETECTED" in e for e in errs2)

    # Concurrent replay across threads with fresh nonce -> strictly 1 PASS
    att_conc = sign_manifest(manifest, signer_id="univerify-test-signer", key_id="k1", private_key=priv)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: IndependentAttestationVerifier(
                    registry=reg, replay_store=SqliteReplayStore(db_path)
                ).verify(manifest, att_conc)[0],
                range(4),
            )
        )
    assert results.count("PASS") == 1
    assert results.count("INVALID") == 3


def test_c4_missing_registry_or_replay_store_is_incomplete(tmp_path: Path) -> None:
    priv, pub_pem = RestrictedFileKeyProvider.generate_keypair()
    manifest = _make_manifest()
    att = sign_manifest(manifest, signer_id="univerify-test-signer", key_id="k1", private_key=priv)

    v_no_reg = IndependentAttestationVerifier(registry=None, replay_store=SqliteReplayStore(tmp_path / "r.db"))
    st1, _ = v_no_reg.verify(manifest, att)
    assert st1 == "INCOMPLETE"

    reg = TrustKeyRegistry()
    reg.register_key(_make_key_entry("k1", pub_pem))
    v_no_replay = IndependentAttestationVerifier(registry=reg, replay_store=None)
    st2, _ = v_no_replay.verify(manifest, att, require_persistent_replay=True)
    assert st2 == "INCOMPLETE"


def test_c4_restricted_key_provider_and_audit_redaction(tmp_path: Path) -> None:
    # Rejects /media/ non-POSIX paths
    with pytest.raises(KeyStorageError):
        RestrictedFileKeyProvider("/media/uniai/UniAi/forbidden_key.pem").store_private_key(
            RestrictedFileKeyProvider.generate_keypair()[0]
        )

    priv, _ = RestrictedFileKeyProvider.generate_keypair()
    key_dir = tmp_path / "keys"
    key_file = key_dir / "signing.pem"
    provider = RestrictedFileKeyProvider(key_file)
    provider.store_private_key(priv)
    loaded = provider.load_private_key()
    assert loaded is not None

    # Insecure permissions (0o644) rejected fail-closed
    os.chmod(key_file, 0o644)
    with pytest.raises(KeyStorageError, match="Insecure permissions"):
        provider.load_private_key()

    # Audit redaction strips private key blocks
    pem_hdr = "-----" + "BEGIN " + "PRIVATE KEY-----"
    pem_ftr = "-----" + "END " + "PRIVATE KEY-----"
    sanitized = sanitize_audit_text(f"err {pem_hdr}\nSECRET\n{pem_ftr} end")
    assert "SECRET" not in sanitized
    assert "[REDACTED_PRIVATE_KEY]" in sanitized
