"""
UPIS Phase 9 Stages 3 & 4: Cryptographic Security, Key Lifecycle, and DB Recovery Drills.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import stat
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from unimemory.db import backup_database, restore_database, run_integrity_diagnostics
from unimemory.engine import UniMemoryEngine
from unimemory.exceptions import DatabaseCorruptionError
from unimemory.project_intelligence.event_key_providers import (
    InMemoryKeyProvider as DirectInMemoryKeyProvider,
)
from unimemory.project_intelligence.event_security import (
    EventSecurityProcessor,
    ExternalKmsKeyProvider,
    InMemoryKeyProvider,
    KeyProviderUnavailableError,
    LocalFileKeyProvider,
    sign_event_envelope,
)
from unimemory.project_intelligence.event_signing import (
    REGISTERED_EVENT_TYPES,
    compute_payload_hash,
)
from unimemory.project_intelligence.event_signing import (
    sign_event_envelope as direct_sign_event_envelope,
)
from unimemory.project_intelligence.event_verification import (
    verify_envelope_signature,
    verify_replay_and_schema,
)
from unimemory.project_intelligence.registry import ProjectRegistry


def test_p9_cryptographic_security_and_secret_hygiene(tmp_path: Path) -> None:
    storage = tmp_path / ".uniforge"
    proj_dir = tmp_path / "proj_sec"
    proj_dir.mkdir(parents=True)
    reg = ProjectRegistry(storage)
    reg.register_project("proj_sec", proj_dir)
    eng = reg.open_project_engine("proj_sec")
    try:
        km = InMemoryKeyProvider()
        h1 = km.register_hmac_key(key_id="hmac-p9-1", source_module="uniexec", secret=b"s" * 32)
        e1 = km.register_ed25519_keypair(key_id="ed-p9-1", source_module="univerify")
        e_exp = km.register_hmac_key(
            key_id="hmac-expired",
            source_module="uniexec",
            secret=b"x" * 32,
            ttl_seconds=-10,
        )
        proc = EventSecurityProcessor(eng.conn, km, authorized_projects={"proj_sec"}, max_event_age_seconds=60)

        # Valid HMAC + Ed25519
        ev_h = sign_event_envelope(
            event_type="exec.completed",
            source_module="uniexec",
            source_instance="runner-1",
            project_id="proj_sec",
            sequence_number=1,
            payload={"task_id": "t1", "status": "SUCCESS"},
            key_record=h1,
        )
        ev_e = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="gate-1",
            project_id="proj_sec",
            sequence_number=1,
            payload={"verification_id": "v1", "decision_status": "PASSED"},
            key_record=e1,
        )
        assert proc.process_event(ev_h).status == "PROCESSED"
        assert proc.process_event(ev_e).status == "PROCESSED"

        # Duplicate, tampered payload, forged signature, replay window, sequence replay
        assert proc.process_event(ev_h).duplicate is True
        tampered = ev_h.model_copy(update={"event_id": "evt_tamp", "idempotency_key": "evt_tamp", "payload": {"task_id": "hack", "status": "SUCCESS"}})
        assert proc.process_event(tampered).error_code == "PAYLOAD_HASH_MISMATCH"
        forged = ev_h.model_copy(update={"event_id": "evt_forg", "idempotency_key": "evt_forg", "signature": "ab" * 32})
        assert proc.process_event(forged).error_code == "BAD_SIGNATURE"

        old_ts = (datetime.now(UTC) - timedelta(seconds=600)).isoformat()
        stale_ev = sign_event_envelope(
            event_type="exec.completed",
            source_module="uniexec",
            source_instance="runner-1",
            project_id="proj_sec",
            sequence_number=2,
            occurred_at=old_ts,
            payload={"task_id": "t-old", "status": "SUCCESS"},
            key_record=h1,
        )
        assert proc.process_event(stale_ev).error_code == "EXPIRED_OR_FUTURE_EVENT"

        replay_seq = sign_event_envelope(
            event_type="exec.completed",
            source_module="uniexec",
            source_instance="runner-1",
            project_id="proj_sec",
            sequence_number=1,
            payload={"task_id": "t-seq", "status": "SUCCESS"},
            key_record=h1,
        )
        assert proc.process_event(replay_seq).error_code == "SEQUENCE_REPLAY"

        # Expired key rejected
        ev_from_exp = sign_event_envelope(
            event_type="exec.completed",
            source_module="uniexec",
            source_instance="runner-1",
            project_id="proj_sec",
            payload={"task_id": "t-exp", "status": "SUCCESS"},
            key_record=e_exp,
        )
        assert proc.process_event(ev_from_exp).error_code == "KEY_EXPIRED"

        # Corrupted LocalFileKeyProvider material / permissions / symlinks
        kdir = tmp_path / "keys"
        kdir.mkdir(mode=0o700)
        short_k = kdir / "short.key"
        short_k.write_bytes(b"too_short")
        os.chmod(short_k, stat.S_IRUSR | stat.S_IWUSR)
        lfp = LocalFileKeyProvider(kdir)
        with pytest.raises(ValueError, match="at least 16 bytes"):
            lfp.load_hmac_key_file(key_id="short", source_module="uniexec", filename="short.key")

        if sys.platform != "win32":
            bad_perm = kdir / "perm.key"
            bad_perm.write_bytes(secrets.token_bytes(32))
            os.chmod(bad_perm, 0o644)
            with pytest.raises(ValueError, match="0600"):
                lfp.load_hmac_key_file(key_id="perm", source_module="uniexec", filename="perm.key")

        # Secret hygiene in failed event inspection
        failed_dump = json.dumps(proc.inspect_failed_events(project_id="proj_sec"))
        assert ("s" * 32) not in failed_dump
        assert "PRIVATE KEY" not in failed_dump

        # Unprovisioned KMS fails closed
        kms = ExternalKmsKeyProvider()
        with pytest.raises(KeyProviderUnavailableError):
            kms.get_key("any-key")
    finally:
        eng.close()


def test_p9_repeated_backup_corrupted_rejection_and_restore_failure_safety(tmp_path: Path) -> None:
    storage = tmp_path / ".uniforge"
    proj_dir = tmp_path / "proj_rec"
    proj_dir.mkdir(parents=True)
    reg = ProjectRegistry(storage)
    info = reg.register_project("proj_rec", proj_dir)
    proj_db = Path(info["intelligence_db_path"])

    # Repeated online backups (3 cycles)
    bkp_dir = tmp_path / "backups"
    backups = [backup_database(proj_db, bkp_dir / f"intel_{i}.db.bak") for i in range(3)]
    assert all(b["integrity_ok"] is True for b in backups)

    # Restore failure safety: corrupted or truncated backup MUST NOT damage original valid DB
    valid_target = tmp_path / "target" / "valid_intelligence.db"
    restore_database(Path(backups[0]["backup_path"]), valid_target)
    pre_sha = hashlib.sha256(valid_target.read_bytes()).hexdigest()

    corrupt_bkp = tmp_path / "corrupt.db.bak"
    corrupt_bkp.write_bytes(b"CORRUPTED_OR_INCOMPLETE_BACKUP_BYTES")
    with pytest.raises(DatabaseCorruptionError):
        restore_database(corrupt_bkp, valid_target)
    post_sha = hashlib.sha256(valid_target.read_bytes()).hexdigest()
    assert pre_sha == post_sha, "Failed restore MUST preserve original target database intact"

    # Registry DB backup & disposable restore drill
    reg_bkp = backup_database(reg.registry_db_path, bkp_dir / "registry.db.bak")
    disp_reg = tmp_path / "disp_reg.db"
    assert restore_database(Path(reg_bkp["backup_path"]), disp_reg)["integrity_ok"] is True
    r_eng = UniMemoryEngine(db_path=valid_target, read_only=True)
    try:
        assert run_integrity_diagnostics(r_eng.conn)["integrity_ok"] is True
    finally:
        r_eng.close()


def test_p9_event_security_submodules_direct_contract() -> None:
    """Verify split event_key_providers, event_signing, and event_verification modules directly."""
    provider = DirectInMemoryKeyProvider()
    rec = provider.register_hmac_key(
        key_id="direct_k1",
        source_module="univerify",
        secret=b"direct-secret-32bytes-minimum-key!!",
    )
    env = direct_sign_event_envelope(
        event_type="verify.started",
        source_module="univerify",
        source_instance="test-worker",
        project_id="proj-direct",
        payload={"verification_id": "v-1"},
        key_record=rec,
    )
    assert "verify.started" in REGISTERED_EVENT_TYPES
    assert env.payload_hash == compute_payload_hash({"verification_id": "v-1"})

    states: list[str] = ["RECEIVED"]
    now_dt = datetime.now(UTC)
    assert (
        verify_envelope_signature(
            env,
            now_dt=now_dt,
            received_at=now_dt.isoformat(),
            states=states,
            existing=None,
            retry_count=0,
            key_provider=provider,
            max_retries=3,
            is_key_revoked_in_db=lambda _kid: False,
            persist_log=lambda *_a, **_kw: None,
        )
        is None
    )
    assert (
        verify_replay_and_schema(
            env,
            now_dt=now_dt,
            received_at=now_dt.isoformat(),
            states=states,
            max_event_age_seconds=60,
            authorized_projects={"proj-direct"},
            get_last_sequence=lambda _sk: 0,
            persist_log=lambda *_a, **_kw: None,
        )
        is None
    )
    assert states == ["RECEIVED", "AUTHENTICATED", "VALIDATED", "ACCEPTED"]
