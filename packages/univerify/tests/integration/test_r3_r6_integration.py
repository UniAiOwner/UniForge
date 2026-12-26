"""
Integration Tests for UVM-R3 (Analysis), UVM-R4 (Evidence), UVM-R5 (Decision), and UVM-R6 (Ecosystem).
"""

from __future__ import annotations

from pathlib import Path
from typer.testing import CliRunner
import pytest

from univerify.analysis.orchestrator import LayeredStaticAnalyzer
from univerify.cli import app
from univerify.decision.evaluator import DecisionEvaluator
from univerify.decision.policy import VerificationPolicy
from univerify.integrations.unibus_publisher import UniBusLifecyclePublisher
from univerify.integrations.unigov_adapter import UniGovVerificationAdapter
from univerify.integrations.uniwatch_adapter import UniWatchReverificationAdapter
from univerify.gatekeeper import Gatekeeper


def test_r3_diff_scanning_ignores_deleted_lines():
    diff = (
        "--- a/app.py\n"
        "+++ b/app.py\n"
        "@@ -1,3 +1,3 @@\n"
        "-def bad(price: float) -> float:\n"
        "+def good(price_paise: int) -> int:\n"
        "     return 0\n"
    )
    rep = LayeredStaticAnalyzer.analyze(diff, filename="app.py")
    assert not any(f.rule_id == "LAW-ACC-001-INTEGER-PAISE" for f in rep.findings)


def test_r3_scan_project_detects_symlink_escape(tmp_path: Path):
    outside = tmp_path.parent / "secret_target.py"
    outside.write_text("x = 1\n")
    link = tmp_path / "escape.py"
    link.symlink_to(outside)
    try:
        runner = CliRunner()
        res = runner.invoke(app, ["scan-project", str(tmp_path)])
        assert res.exit_code != 0
        assert "SYMLINK-ESCAPE-DENIED" in res.output
    finally:
        outside.unlink(missing_ok=True)


def test_r5_decision_precedence_invalid_over_fail_over_incomplete():
    policy = VerificationPolicy(require_tests=True)
    status, _ = DecisionEvaluator.evaluate(
        policy=policy,
        l1_invariants=None,
        l2_proofs=[],
        l3_score=None,
        l4_run=None,
        artifact_digest_valid=False,
    )
    assert status == "INVALID"


def test_r6_unigov_adapter_verify_fn_blocks_host_fallback(tmp_path: Path):
    adapter = UniGovVerificationAdapter()
    verify_fn = adapter.as_verify_fn(task_id="T-R6")
    code, out = verify_fn(tmp_path, "bash -c echo")
    assert code != 0
    assert "INVALID" in out


def test_r6_unibus_publisher_emits_lifecycle_events(tmp_path: Path):
    pytest.importorskip("unibus")
    from unibus.bus import UniBus

    bus = UniBus(db_path=tmp_path / "bus.db", socket_path=tmp_path / "bus.sock")
    pub = UniBusLifecyclePublisher(bus=bus, ipc_secret="test-secret-r6")
    gk = Gatekeeper()
    code = '"""Doc."""\ndef add(a: int, b: int) -> int:\n    assert a >= 0\n    return a + b\n'
    res, manifest, att = gk.verify_code_with_evidence(code, filename="add.py", correlation_id="corr-r6")
    pub.publish_gate_started(
        verification_id=manifest.verification_id,
        correlation_id="corr-r6",
        artifact_digest=manifest.artifact_identity.artifact_sha256,
    )
    pub.publish_gate_result(manifest=manifest, attestation=att, decision=res.decision_status or "PASS")
    events = bus.poll_events(limit=10)
    topics = {e.topic for e in events}
    assert {"univerify.gate.started", "univerify.gate.completed", "univerify.gate.passed"}.issubset(topics)


def test_r6_uniwatch_reverification_invalidates_modified_code():
    watcher = UniWatchReverificationAdapter()
    needs1, d1 = watcher.requires_reverification("a.py", "x = 1\n")
    assert needs1
    watcher.record_verified("a.py", d1)
    needs2, _ = watcher.requires_reverification("a.py", "x = 1\n")
    assert not needs2
    needs3, _ = watcher.requires_reverification("a.py", "x = 2\n")
    assert needs3
