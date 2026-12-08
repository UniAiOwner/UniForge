"""UE-SCC 1.1 (UE11-T12) Tests: Normalized Audit Redaction & Runtime Checkpoints."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from uniexec.audit import AuditIntegrityError, SQLiteAuditSink
from uniexec.models import AuditRecord
from uniexec.runtime import build_default_compat_engine


def test_adv11_13_normalized_and_nested_audit_redaction(tmp_path: Path) -> None:
    sink = SQLiteAuditSink(str(tmp_path / "audit.db"), signing_key=b"a" * 32)
    nested = json.dumps({"accessToken": "tok-123", "nested": [{"privateKey": "pk-456"}], "safe": "ok"})
    sink.append(
        AuditRecord(
            event_id="evt-norm-1",
            task_id="t-1",
            actor_id="a-1",
            event_type="TEST",
            policy_version="1",
            decision_id=None,
            outcome="OK",
            details={
                "privateKey": "raw-1",
                "PrivateKey": "raw-2",
                "private_key": "raw-3",
                "private-key": "raw-4",
                "payload_json": nested,
                "safe_field": "visible",
            },
        )
    )
    snap = sink.snapshot()[0]
    for k in ("privateKey", "PrivateKey", "private_key", "private-key"):
        assert snap.details[k] == "[REDACTED]"
    assert snap.details["safe_field"] == "visible"
    parsed = json.loads(snap.details["payload_json"])
    assert parsed["accessToken"] == "[REDACTED]"
    assert parsed["nested"][0]["privateKey"] == "[REDACTED]"
    assert parsed["safe"] == "ok"


def test_adv11_14_runtime_checkpoint_detects_tail_truncation(tmp_path: Path) -> None:
    state_dir = tmp_path / "state"
    engine = build_default_compat_engine(state_dir=state_dir)
    # Emit an audit event via engine's underlying UniExecEngine audit_sink
    engine.engine.audit_sink.append(
        AuditRecord(
            event_id="evt-ckpt-1",
            task_id="t-1",
            actor_id="a-1",
            event_type="TEST",
            policy_version="1",
            decision_id=None,
            outcome="OK",
            details={},
        )
    )
    assert (state_dir / "audit.checkpoint").is_file()

    # Simulate out-of-band tail truncation on audit.db
    conn = sqlite3.connect(str(state_dir / "audit.db"))
    conn.execute("DELETE FROM audit_records WHERE event_id = 'evt-ckpt-1'")
    conn.commit()
    conn.close()

    with pytest.raises(AuditIntegrityError, match="checkpoint"):
        build_default_compat_engine(state_dir=state_dir)
