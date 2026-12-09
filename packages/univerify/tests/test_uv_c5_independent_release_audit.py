"""
UV-C5 Independent Release Audit Tests.
Validates the four UV-C4 security audit items (A-D) and clean-room separation:
A. Strict v2.0 policy rejects v1.0 downgrade attempts unless allow_legacy_v1=True.
B. RestrictedFileKeyProvider rejects symlinks, hardlinks, and permission tampering.
C. TrustKeyRegistry.load enforces out-of-band expected_registry_sha256 trust anchor.
D. Clean-room isolated subprocess (zero private key, fresh replay store, pinned anchor) verifies v2.0 attestation.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from univerify.evidence.artifact_identity import compute_artifact_identity_from_code
from univerify.evidence.attestation import AttestationEnvelope, sign_manifest
from univerify.evidence.independent_verifier import IndependentAttestationVerifier
from univerify.evidence.key_provider import KeyStorageError, RestrictedFileKeyProvider
from univerify.evidence.manifest import EvidenceManifest
from univerify.evidence.replay_store import SqliteReplayStore
from univerify.evidence.trust_registry import (
    TrustKeyRegistry,
    TrustedKeyEntry,
    compute_public_key_fingerprint,
)


def _make_manifest(code: str = "def mul(a: int, b: int) -> int:\n    return a * b\n") -> EvidenceManifest:
    art = compute_artifact_identity_from_code(code, filename="mul.py")
    m = EvidenceManifest(
        verification_id="v-c5-1",
        correlation_id="corr-c5-1",
        artifact_identity=art,
        original_digest=art.artifact_sha256,
        tested_digest=art.artifact_sha256,
        final_digest=art.artifact_sha256,
        decision="PASS",
    )
    m.manifest_digest = m.compute_digest()
    return m


def _make_key_entry(
    key_id: str,
    pub_pem: str,
    *,
    signer_id: str = "univerify-audit-signer",
    status: str = "ACTIVE",
) -> TrustedKeyEntry:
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


def test_c5_a_legacy_v1_downgrade_rejected_by_default(tmp_path: Path) -> None:
    priv, pub_pem = RestrictedFileKeyProvider.generate_keypair()
    reg = TrustKeyRegistry()
    reg.register_key(_make_key_entry("k1", pub_pem))
    replay = SqliteReplayStore(tmp_path / "replay.db")
    verifier = IndependentAttestationVerifier(registry=reg, replay_store=replay)

    manifest = _make_manifest()
    v1_sig = base64.b64encode(priv.sign(manifest.manifest_digest.encode("utf-8"))).decode("ascii")
    now = datetime.now(timezone.utc)
    v1_att = AttestationEnvelope(
        schema_version="1.0",
        attestation_id="att-v1-legacy",
        signed=True,
        signer_id="univerify-audit-signer",
        key_id="k1",
        algorithm="Ed25519",
        manifest_digest=manifest.manifest_digest,
        signature_b64=v1_sig,
        issued_at=now.isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(),
        nonce="nonce-v1-legacy-001",
    )

    # Default strict policy MUST reject v1.0 downgrade
    status, errs = verifier.verify(manifest, v1_att)
    assert status == "INVALID"
    assert any("LEGACY_SCHEMA_V1_REJECTED" in e for e in errs)

    # Explicit historical compatibility mode accepts valid v1.0 signature
    status_hist, errs_hist = verifier.verify(manifest, v1_att, allow_legacy_v1=True)
    assert status_hist == "PASS"
    assert errs_hist == []


def test_c5_b_restricted_key_provider_blocks_symlink_hardlink_and_perms() -> None:
    with tempfile.TemporaryDirectory(prefix="uv_c5_key_") as td:
        base = Path(td)
        key_dir = base / "keys"
        key_dir.mkdir(mode=0o700)
        os.chmod(key_dir, 0o700)

        real_key = key_dir / "signing.pem"
        priv, _ = RestrictedFileKeyProvider.generate_keypair()
        provider = RestrictedFileKeyProvider(real_key)
        provider.store_private_key(priv)
        loaded = provider.load_private_key()
        assert loaded is not None

        # Symlink attack rejected
        sym_key = key_dir / "signing_sym.pem"
        sym_key.symlink_to(real_key)
        with pytest.raises(KeyStorageError, match="Symlink rejected"):
            RestrictedFileKeyProvider(sym_key).load_private_key()

        # Hardlink attack rejected (st_nlink > 1)
        hard_key = key_dir / "signing_hard.pem"
        os.link(real_key, hard_key)
        with pytest.raises(KeyStorageError, match="Hardlinked private key rejected"):
            RestrictedFileKeyProvider(real_key).load_private_key()
        hard_key.unlink()

        # Permission tamper rejected
        os.chmod(real_key, 0o644)
        with pytest.raises(KeyStorageError, match="Insecure permissions"):
            provider.load_private_key()


def test_c5_c_trust_registry_rejects_self_rehashed_replacement(tmp_path: Path) -> None:
    _, pub_a = RestrictedFileKeyProvider.generate_keypair()
    reg_trusted = TrustKeyRegistry()
    reg_trusted.register_key(_make_key_entry("k1", pub_a))
    reg_path = tmp_path / "trust_registry.json"
    pinned_sha256 = reg_trusted.save(reg_path)

    # Attacker replaces registry.json with rogue key and updates embedded registry_sha256
    _, pub_rogue = RestrictedFileKeyProvider.generate_keypair()
    reg_rogue = TrustKeyRegistry()
    reg_rogue.register_key(_make_key_entry("k1", pub_rogue))
    reg_rogue.save(reg_path)

    # Loading WITHOUT anchor passes internal hash, but WITH out-of-band anchor MUST fail
    with pytest.raises(ValueError, match="TRUST_REGISTRY_ANCHOR_MISMATCH"):
        TrustKeyRegistry.load(reg_path, expected_registry_sha256=pinned_sha256)

    # Restoring genuine registry passes pinned anchor
    reg_trusted.save(reg_path)
    loaded = TrustKeyRegistry.load(reg_path, expected_registry_sha256=pinned_sha256)
    assert loaded.compute_registry_digest() == pinned_sha256


def test_c5_d_clean_room_subprocess_independent_verification() -> None:
    """
    Spawn a completely isolated Python subprocess (`-I`) with:
    - Zero private key material in the clean-room directory or env
    - Independently saved trust_registry.json + out-of-band pinned digest
    - Fresh SQLite replay store inside the clean-room directory
    """
    univerify_src = str(Path(__file__).resolve().parents[1] / "src")

    with tempfile.TemporaryDirectory(prefix="uv_c5_sign_") as sign_td, tempfile.TemporaryDirectory(
        prefix="uv_c5_cleanroom_"
    ) as clean_td:
        sign_dir = Path(sign_td)
        clean_dir = Path(clean_td)

        # Signer side (isolated from clean_dir)
        priv, pub_pem = RestrictedFileKeyProvider.generate_keypair()
        key_dir = sign_dir / "private"
        key_dir.mkdir(mode=0o700)
        os.chmod(key_dir, 0o700)
        key_provider = RestrictedFileKeyProvider(key_dir / "prod_sim.pem")
        key_provider.store_private_key(priv)

        manifest = _make_manifest("def clean_room_target(x: int) -> int:\n    return x + 42\n")
        loaded_priv = key_provider.load_private_key()
        att = sign_manifest(
            manifest,
            signer_id="univerify-audit-signer",
            key_id="cleanroom-k1",
            private_key=loaded_priv,
        )

        # Distribute ONLY public trust registry + manifest + attestation to clean room
        reg = TrustKeyRegistry()
        reg.register_key(_make_key_entry("cleanroom-k1", pub_pem))
        reg_path = clean_dir / "trust_registry.json"
        pinned_digest = reg.save(reg_path)

        (clean_dir / "manifest.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        (clean_dir / "attestation.json").write_text(att.model_dump_json(indent=2), encoding="utf-8")

        script = (
            "import json, sys\n"
            f"sys.path.insert(0, {univerify_src!r})\n"
            "from pathlib import Path\n"
            "from univerify.evidence.manifest import EvidenceManifest\n"
            "from univerify.evidence.attestation import AttestationEnvelope\n"
            "from univerify.evidence.trust_registry import TrustKeyRegistry\n"
            "from univerify.evidence.replay_store import SqliteReplayStore\n"
            "from univerify.evidence.independent_verifier import IndependentAttestationVerifier\n"
            f"clean = Path({str(clean_dir)!r})\n"
            "m = EvidenceManifest.model_validate_json((clean / 'manifest.json').read_text())\n"
            "a = AttestationEnvelope.model_validate_json((clean / 'attestation.json').read_text())\n"
            f"r = TrustKeyRegistry.load(clean / 'trust_registry.json', expected_registry_sha256={pinned_digest!r})\n"
            "rs = SqliteReplayStore(clean / 'fresh_replay.db')\n"
            "v = IndependentAttestationVerifier(registry=r, replay_store=rs)\n"
            "status, errs = v.verify(m, a, expected_artifact_digest=m.artifact_identity.artifact_sha256)\n"
            "print(json.dumps({'status': status, 'errors': errs}))\n"
            "assert status == 'PASS' and errs == [], (status, errs)\n"
        )

        proc = subprocess.run(
            [sys.executable, "-I", "-c", script],
            cwd=str(clean_dir),
            env={"PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"
        out = json.loads(proc.stdout.strip().splitlines()[-1])
        assert out == {"status": "PASS", "errors": []}
