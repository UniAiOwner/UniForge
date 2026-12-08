"""
UPIS Phase 8 Controlled Single-Host operator Test Suite (Workflows A-H).

Uses LocalFileKeyProvider (0700 keys dir, 0600 keys), isolated operator storage,
Global Intelligence disabled, read-only doctor, and online SQLite WAL backup/restore.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import stat
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from typer.testing import CliRunner

from unibus import UniBus
from unimemory.db import backup_database, restore_database, run_integrity_diagnostics
from unimemory.engine import UniMemoryEngine
from unimemory.project_intelligence.adapters import UniBusAdapter
from unimemory.project_intelligence.cli import upis_app
from unimemory.project_intelligence.event_security import (
    ExternalKmsKeyProvider,
    LocalFileKeyProvider,
    sign_event_envelope,
)
from unimemory.project_intelligence.global_intelligence import GlobalGovernanceError
from unimemory.project_intelligence.proposals import ApprovalGovernanceError, KnowledgeProposalManager
from unimemory.project_intelligence.registry import ProjectRegistry
from uniexec.engine import UniExecEngine
from uniexec.models import ExecutionRequest
from uniexec.policy import PolicyContext
from univerify.gatekeeper import Gatekeeper
from uniwatch.watcher import audit_file


def _snapshot_hashes(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def test_p8_controlled_single_host_pilot_workflows_a_through_h(tmp_path: Path) -> None:
    pilot_storage = tmp_path / ".uniforge" / "phase8_pilot"
    pilot_repo = tmp_path / "pilot_repo"
    pilot_repo.mkdir(parents=True)
    (pilot_repo / "SPEC.md").write_text(
        "---\ntitle: operator Service Spec\nstatus: APPROVED\n---\n"
        "# operator Service\n- REQ-operator-01: Keep all ledger balances in integer paise.\n",
        encoding="utf-8",
    )
    src_file = pilot_repo / "ledger.py"
    src_file.write_text(
        "def add_paise(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )

    # Stage D: LocalFileKeyProvider with 0o700 dir and 0o600 operator-only keys
    keys_dir = pilot_storage / "keys"
    keys_dir.mkdir(parents=True, mode=0o700)
    os.chmod(keys_dir, 0o700)

    watch_secret_path = keys_dir / "pilot_watch.key"
    watch_secret_path.write_bytes(secrets.token_bytes(32))
    os.chmod(watch_secret_path, stat.S_IRUSR | stat.S_IWUSR)

    exec_secret_path = keys_dir / "pilot_exec.key"
    exec_secret_path.write_bytes(secrets.token_bytes(32))
    os.chmod(exec_secret_path, stat.S_IRUSR | stat.S_IWUSR)

    priv = Ed25519PrivateKey.generate()
    ed_priv_path = keys_dir / "pilot_verify_priv.pem"
    ed_pub_path = keys_dir / "pilot_verify_pub.pem"
    ed_priv_path.write_bytes(
        priv.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    ed_pub_path.write_bytes(
        priv.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    os.chmod(ed_priv_path, stat.S_IRUSR | stat.S_IWUSR)
    os.chmod(ed_pub_path, 0o644)

    lfp = LocalFileKeyProvider(keys_dir)
    watch_key = lfp.load_hmac_key_file(key_id="operator-watch-k1", source_module="uniwatch", filename="pilot_watch.key")
    exec_key = lfp.load_hmac_key_file(key_id="operator-exec-k1", source_module="uniexec", filename="pilot_exec.key")
    verify_key = lfp.load_ed25519_key_files(
        key_id="operator-verify-ed1",
        source_module="univerify",
        public_filename="pilot_verify_pub.pem",
        private_filename="pilot_verify_priv.pem",
    )
    assert ExternalKmsKeyProvider().provider_health().status == "UNPROVISIONED"

    # Workflow A: Registration & Global Intelligence disabled (deny-by-default)
    reg = ProjectRegistry(pilot_storage)
    reg_info = reg.register_project("pilot_proj", pilot_repo, project_name="Phase 8 operator")
    assert Path(reg_info["intelligence_db_path"]).is_file()
    gl = reg.get_global_intelligence()
    assert gl.get_sharing_policy("pilot_proj").authorized is False
    with pytest.raises(GlobalGovernanceError, match="deny-by-default"):
        gl.submit_candidate(
            project_id="pilot_proj",
            category="ARCHITECTURAL_PATTERN",
            title="Should Fail",
            description="Global Intelligence sharing is disabled during Phase 8 operator.",
        )

    runner = CliRunner()
    bus_db = pilot_storage / "bus.db"
    bus = UniBus(db_path=bus_db)
    eng = reg.open_project_engine("pilot_proj")
    try:
        adapter = UniBusAdapter(
            eng.conn,
            bus=bus,
            key_provider=lfp,
            project_root=pilot_repo,
            authorized_projects={"pilot_proj"},
            max_retries=2,
        )

        # Workflow B & C: UniWatch live audit -> signed event -> UniBus -> idempotent proposal
        audit_res = audit_file(src_file)
        assert audit_res.is_passed is True
        w_env = adapter.watch_adapter.build_signed_event_from_audit(
            audit_result=audit_res,
            project_id="pilot_proj",
            project_root=pilot_repo,
            key_record=watch_key,
            sequence_number=1,
        )
        adapter.publish_signed_envelope(w_env)
        drained_w = adapter.drain_topic(limit=5)
        assert len(drained_w) == 1 and drained_w[0].status == "PROCESSED"
        assert adapter.processor.process_event(w_env).duplicate is True
        # Tampered/unsigned rejection
        forged = w_env.model_copy(update={"event_id": "evt_bad", "idempotency_key": "evt_bad", "signature": "ff" * 32})
        assert adapter.processor.process_event(forged).status == "INVALID_SIGNATURE"

        # Workflow D: UniExec live execution -> signed event -> evidence proposal (NOT verified)
        exec_res = UniExecEngine().execute(
            ExecutionRequest(
                source="print('pilot_ok')",
                actor_id="pilot_runner",
                task_id="operator-task-1",
            ),
            PolicyContext(actor_id="pilot_runner", task_id="operator-task-1"),
        )
        ex_env = adapter.exec_adapter.build_signed_event_from_execution(
            execution_result=exec_res,
            project_id="pilot_proj",
            aggregate_id="ledger.py",
            key_record=exec_key,
            sequence_number=1,
        )
        adapter.publish_signed_envelope(ex_env)
        drained_ex = adapter.drain_topic(limit=5)
        assert len(drained_ex) == 1 and drained_ex[0].status == "PROCESSED"

        # Workflow E: UniVerify live gatekeeper -> Ed25519 signed event -> evidence proposal
        gate_res, manifest, _ = Gatekeeper().verify_code_with_evidence(
            code_text=src_file.read_text(encoding="utf-8"),
            filename="ledger.py",
        )
        v_env = adapter.verify_adapter.build_signed_event_from_gate_result(
            gate_result=gate_res,
            manifest=manifest,
            project_id="pilot_proj",
            target="ledger.py",
            key_record=verify_key,
            sequence_number=1,
        )
        adapter.publish_signed_envelope(v_env)
        drained_v = adapter.drain_topic(limit=5)
        assert len(drained_v) == 1 and drained_v[0].status == "PROCESSED"

        # Workflow F: Proposal governance (adapters/agents blocked; pending awaits founder)
        pm = KnowledgeProposalManager(eng.conn)
        props = pm.list_proposals(project_scope="pilot_proj")
        assert len(props) >= 1
        with pytest.raises(ApprovalGovernanceError):
            pm.decide_proposal(
                proposal_id=props[0]["proposal_id"],
                project_scope="pilot_proj",
                decision="APPROVED",
                actor_id="adapter:univerify",
                actor_type="adapter",
            )

        # Workflow G: Transient failure -> dead-letter -> safe_replay -> key revocation
        retry_env = sign_event_envelope(
            event_type="watch.source_changed",
            source_module="uniwatch",
            source_instance="operator",
            project_id="pilot_proj",
            payload={"file_path": "ledger.py", "content_hash": "h1"},
            key_record=watch_key,
        )
        assert adapter.processor.process_event(retry_env, handler=lambda _e: (_ for _ in ()).throw(RuntimeError("io"))).status == "RETRY_PENDING"
        replayed = adapter.processor.safe_replay_event(retry_env.event_id, handler=lambda _e: "prop-replayed")
        assert replayed.status == "PROCESSED"
    finally:
        eng.close()

    # Workflow F2: Read-only UPIS doctor CLI with byte-identical storage check
    before_hashes = _snapshot_hashes(pilot_storage)
    r_doc = runner.invoke(
        upis_app,
        ["doctor", "pilot_proj", "--storage", str(pilot_storage), "--bus-db", str(bus_db), "--verbose", "--json"],
    )
    after_hashes = _snapshot_hashes(pilot_storage)
    assert r_doc.exit_code == 0, r_doc.output
    doc = json.loads(r_doc.output)
    assert doc["healthy"] is True and doc["read_only"] is True
    assert doc["checks"]["global_intelligence"]["project_sharing_authorized"] is False
    assert doc["checks"]["dependency_dag"]["passed"] is True
    assert before_hashes == after_hashes

    # Workflow H: Online SQLite WAL backup + isolated disposable restore
    bkp = backup_database(Path(reg_info["intelligence_db_path"]), pilot_storage / "backups" / "operator.db.bak")
    assert bkp["integrity_ok"] is True
    disp_target = tmp_path / "disposable_restore" / "pilot_restored.db"
    rst = restore_database(Path(bkp["backup_path"]), disp_target)
    assert rst["integrity_ok"] is True
    r_eng = UniMemoryEngine(db_path=disp_target, read_only=True)
    try:
        assert run_integrity_diagnostics(r_eng.conn)["integrity_ok"] is True
    finally:
        r_eng.close()
