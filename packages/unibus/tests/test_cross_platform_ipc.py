"""Cross-platform IPC HMAC & scoped lease migration tests for UniBus."""

from pathlib import Path
from unibus.db import DatabaseManager
from unibus.uds import sign_ipc_payload, verify_ipc_payload


def test_ipc_hmac_rejects_unauthenticated_or_tampered_payloads() -> None:
    secret = "unibus-test-token-2026"
    signed = sign_ipc_payload({"topic": "build.done", "ok": True}, secret)
    assert verify_ipc_payload(signed, secret) == {"topic": "build.done", "ok": True}
    assert verify_ipc_payload({"topic": "spoofed"}, secret) is None
    assert verify_ipc_payload(signed, "wrong-secret") is None


def test_leases_table_has_scope_column(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "bus.db")
    conn = db.get_connection()
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(work_leases)").fetchall()}
        assert "scope" in cols
    finally:
        conn.close()
