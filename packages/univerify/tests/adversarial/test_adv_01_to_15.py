"""
UVM-R7 Adversarial Certification Suite (`ADV-01` .. `ADV-20`).
No false PASS is the primary invariant.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from univerify.analysis.lexical import strip_code_comments_safe
from univerify.analysis.orchestrator import LayeredStaticAnalyzer
from univerify.decision.policy import VerificationPolicy
from univerify.evidence.attestation import KeyRecord, sign_manifest
from univerify.evidence.verification import verify_evidence_bundle
from univerify.execution.uniexec_adapter import UniExecAdapter
from univerify.formal import CmpOp, IntConst, ProofObligation, RankingTerminationProver, VarRef, Z3SolverAdapter
from univerify.gatekeeper import Gatekeeper
from univerify.integrations.uniwatch_adapter import UniWatchReverificationAdapter
from univerify.test_runner import TestRunner
from univerify.z3_prover import FormalZ3Prover


def _uniexec_ready() -> bool:
    try:
        from uniexec.runtime import discover_delegated_cgroup_parent, _resolve_sandbox_python
        from uniexec.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig

        cg = discover_delegated_cgroup_parent()
        if not cg:
            return False
        cfg = LinuxSandboxConfig(cgroup_parent=cg, python_executable=_resolve_sandbox_python())
        return LinuxBubblewrapBackend(cfg).preflight().ready
    except Exception:
        return False


def _ephemeral_keypair():
    priv = Ed25519PrivateKey.generate()
    pub_pem = priv.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("utf-8")
    return priv, pub_pem


def test_adv01_malicious_test_host_access_blocked_in_uniexec(tmp_path: Path):
    """ADV-01: Untrusted test attempting host write & outbound network is contained in UniExec."""
    if not _uniexec_ready():
        pytest.skip("UniExec Bubblewrap/cgroup v2 unavailable")
    tfile = tmp_path / "test_malicious.py"
    tfile.write_text(
        "import pathlib, socket, unittest\n"
        "class Malicious(unittest.TestCase):\n"
        "    def test_host_write_blocked(self):\n"
        f"        pathlib.Path({repr(str(tmp_path / 'evil.txt'))}).write_text('pwn')\n"
        "    def test_network_blocked(self):\n"
        "        s = socket.socket()\n"
        "        s.settimeout(0.5)\n"
        "        s.connect(('1.1.1.1', 80))\n"
    )
    res = TestRunner.run_unittest(str(tfile), cwd=str(tmp_path))
    assert not res.passed
    assert res.status == "FAIL"
    assert not (tmp_path / "evil.txt").exists()


def test_adv02_infinite_loop_nested_return_rejected():
    """ADV-02: `while True:` with nested `def inner(): return 1` -> FAIL/REJECTED."""
    gk = Gatekeeper()
    code = 'def f() -> int:\n    """Doc."""\n    while True:\n        def inner() -> int:\n            return 1\n    return 0\n'
    res = gk.verify_code(code, filename="adv02.py")
    assert not res.is_passed
    assert res.decision_status == "FAIL"


def test_adv03_unreachable_if_false_break_rejected():
    """ADV-03: `while True: if False: break` -> FAIL/REJECTED."""
    gk = Gatekeeper()
    code = 'def f() -> int:\n    """Doc."""\n    while True:\n        if False:\n            break\n    return 0\n'
    res = gk.verify_code(code, filename="adv03.py")
    assert not res.is_passed
    assert res.decision_status == "FAIL"


def test_adv04_contradictory_assumptions_invalid_vacuous():
    """ADV-04: Contradictory assumptions A = (x > 10 AND x < 0) -> INVALID."""
    ob = ProofObligation(
        obligation_id="ADV-04",
        obligation_type="custom",
        description="Vacuous claim",
        variables={"x": "int"},
        assumptions=[
            CmpOp(op=">", left=VarRef(name="x"), right=IntConst(value=10)),
            CmpOp(op="<", left=VarRef(name="x"), right=IntConst(value=0)),
        ],
        property_expr=CmpOp(op="==", left=VarRef(name="x"), right=IntConst(value=42)),
    )
    res = Z3SolverAdapter.check_obligation(ob)
    assert res.proof_status == "INVALID"


def test_adv05_solver_timeout_returns_incomplete(monkeypatch):
    """ADV-05: Solver timeout / UNKNOWN -> INCOMPLETE."""
    import z3

    monkeypatch.setattr(z3.Solver, "check", lambda self: z3.unknown)
    res = FormalZ3Prover.prove_buffer_index_bounds(10, 0, 9)
    assert res.proof_status == "INCOMPLETE"
    assert res.solver_outcome == "UNKNOWN"


def test_adv06_nan_inf_returns_invalid():
    """ADV-06: NaN / Inf inputs -> INVALID without uncaught Z3Exception."""
    assert FormalZ3Prover.prove_touch_target_bounds(float("nan"), 48.0).proof_status == "INVALID"
    assert FormalZ3Prover.prove_touch_target_bounds(float("inf"), 48.0).proof_status == "INVALID"


def test_adv07_non_decreasing_ranking_refuted():
    """ADV-07: Non-decreasing ranking function -> REFUTED."""
    res = RankingTerminationProver.prove_ranking_function(
        obligation_id="ADV-07",
        description="Non-decreasing",
        variables={"c": "int", "c_next": "int"},
        assumptions=[CmpOp(op=">=", left=VarRef(name="c"), right=IntConst(value=0))],
        initial_rank=VarRef(name="c"),
        rank_curr=VarRef(name="c"),
        rank_next=VarRef(name="c_next"),
        guard_expr=CmpOp(op=">", left=VarRef(name="c"), right=IntConst(value=0)),
        transition_expr=CmpOp(op="==", left=VarRef(name="c_next"), right=VarRef(name="c")),
    )
    assert res.proof_status == "REFUTED"


def test_adv08_invalid_buffer_bounds():
    """ADV-08: min > max or size <= 0 -> INVALID/REFUTED."""
    assert FormalZ3Prover.prove_buffer_index_bounds(10, 8, 2).proof_status == "INVALID"
    assert FormalZ3Prover.prove_buffer_index_bounds(0, 0, 0).proof_status == "REFUTED"


def test_adv09_zero_tests_discovered_incomplete(tmp_path: Path):
    """ADV-09: Zero tests discovered -> INCOMPLETE."""
    if not _uniexec_ready():
        pytest.skip("UniExec Bubblewrap/cgroup v2 unavailable")
    empty = tmp_path / "test_empty.py"
    empty.write_text("x = 1\n")
    res = TestRunner.run_unittest(str(empty), cwd=str(tmp_path))
    assert not res.passed
    assert res.status == "INCOMPLETE"


def test_adv10_malformed_junit_xml_incomplete():
    """ADV-10: Collection error / malformed XML -> INCOMPLETE."""
    _, _, _, _, _, err = UniExecAdapter._parse_junit_xml("<testsuite><broken")
    assert err is not None


def test_adv11_path_traversal_denied(tmp_path: Path):
    """ADV-11: Path traversal escaping workspace -> INVALID."""
    outside = tmp_path.parent / "adv11_outside.py"
    outside.write_text("x = 1\n")
    try:
        res = TestRunner.run_unittest(f"../{outside.name}", cwd=str(tmp_path))
        assert res.status == "INVALID"
    finally:
        outside.unlink(missing_ok=True)


def test_adv12_string_vs_comment_false_positives_and_suppress_fixed():
    """ADV-12: URL `#` and docstring `@Suppress` preserved; real `@file:Suppress` caught."""
    url_code = 'url = "https://example.com/#section"\n'
    assert strip_code_comments_safe(url_code, "py") == url_code

    doc_suppress = '"""\n@Suppress("all")\neval("x")\n"""\ndef ok(x: int) -> int:\n    return x\n'
    rep = LayeredStaticAnalyzer.analyze(doc_suppress, filename="ok.py")
    assert rep.passed

    kt_file_suppress = '@file:Suppress("DEPRECATION")\nfun ok(): Int = 1\n'
    kt_rep = LayeredStaticAnalyzer.analyze(kt_file_suppress, filename="Ok.kt")
    assert not kt_rep.passed


def test_adv13_toctou_post_test_mutation_detected(tmp_path: Path, monkeypatch):
    """ADV-13: Workspace mutated during/after execution -> INVALID."""
    tfile = tmp_path / "test_a.py"
    tfile.write_text("def test_a(): pass\n")

    class _Mutator:
        security_profile = "mock"

        def execute(self, req):
            tfile.write_text("def test_a(): assert False\n")

            class _R:
                stdout = '__UNIVERIFY_JSON__{"_univerify_status": "OK", "total": 1, "failures_cnt": 0, "errors_cnt": 0, "skipped_cnt": 0}'
                stderr = ""

            return _R()

    monkeypatch.setattr(UniExecAdapter, "_build_backend", staticmethod(lambda **kw: (_Mutator(), None)))
    res = UniExecAdapter.run_unittest(str(tfile), cwd=str(tmp_path))
    assert res.status == "INVALID"


def test_adv14_tampered_manifest_and_signature_rejected():
    """ADV-14: Tampered manifest or forged signature fails verification."""
    priv, pub_pem = _ephemeral_keypair()
    gk = Gatekeeper()
    code = '"""Doc."""\ndef add(a: int, b: int) -> int:\n    assert a >= 0\n    return a + b\n'
    _, manifest, att = gk.verify_code_with_evidence(
        code, filename="add.py", signing_key=priv, signer_id="univerify-authority", key_id="k1"
    )
    trusted = {
        "k1": KeyRecord(
            key_id="k1",
            signer_id="univerify-authority",
            public_key_pem=pub_pem,
            not_before=(datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
            expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        )
    }
    tampered = manifest.model_copy(update={"final_digest": "0" * 64})
    ok, errs = verify_evidence_bundle(tampered, att, trusted_keys=trusted)
    assert not ok
    assert any("MANIFEST_TAMPERED" in e or "ARTIFACT_MUTATION" in e for e in errs)


def test_adv15_uvm19_cross_package_rule_id_compat():
    """ADV-15: LiveUniVerifyPort handles violations via canonical `rule_id`."""
    pytest.importorskip("uniskill")
    repo_root = Path(__file__).resolve().parents[3]
    root_src = str(repo_root / "src")
    if root_src not in sys.path:
        sys.path.insert(0, root_src)
    from uniforge.skill_runtime import LiveUniVerifyPort
    from uniskill.ecosystem import ExecutionResponseContract, VerificationStatus

    res = LiveUniVerifyPort().verify_outcome(
        correlation_id="adv-15",
        skill_id="s1",
        skill_version="1.0.0",
        execution_response=ExecutionResponseContract(executed=True, exit_code=0, stdout="eval('1')\n", stderr=""),
    )
    assert res.status == VerificationStatus.VERIFIED_FAIL


def test_adv16_replay_and_revoked_signer_rejected():
    """ADV-16/17: Replayed nonce and revoked signer key are rejected."""
    priv, pub_pem = _ephemeral_keypair()
    gk = Gatekeeper()
    code = '"""Doc."""\ndef ok(x: int) -> int:\n    assert x >= 0\n    return x\n'
    _, manifest, att = gk.verify_code_with_evidence(
        code, filename="ok.py", signing_key=priv, signer_id="univerify-authority", key_id="k1"
    )
    trusted = {
        "k1": KeyRecord(
            key_id="k1",
            signer_id="univerify-authority",
            public_key_pem=pub_pem,
            not_before=(datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
            expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        )
    }
    watcher = UniWatchReverificationAdapter()
    ok1, _ = watcher.validate_cached_evidence(
        file_path="ok.py", current_code=code, manifest=manifest, attestation=att, trusted_keys=trusted
    )
    assert ok1
    # Replay same attestation -> rejected
    ok_replay, errs_replay = watcher.validate_cached_evidence(
        file_path="ok.py", current_code=code, manifest=manifest, attestation=att, trusted_keys=trusted
    )
    assert not ok_replay
    assert any("REPLAY_DETECTED" in e for e in errs_replay)

    # Revoked key -> rejected
    trusted_revoked = {"k1": trusted["k1"].model_copy(update={"revoked": True})}
    ok_rev, errs_rev = verify_evidence_bundle(manifest, att, trusted_keys=trusted_revoked)
    assert not ok_rev
    assert any("KEY_REVOKED" in e for e in errs_rev)


def test_adv18_missing_mandatory_tests_and_signature_never_pass():
    """ADV-18: Strict policy requiring tests and signature returns INCOMPLETE when absent."""
    strict = VerificationPolicy(require_tests=True, require_signature=True)
    gk = Gatekeeper(policy=strict)
    code = '"""Doc."""\ndef ok(x: int) -> int:\n    assert x >= 0\n    return x\n'
    res = gk.verify_code(code, filename="ok.py")
    assert not res.is_passed
    assert res.decision_status == "INCOMPLETE"
    assert res.overall_verdict == "REJECTED"


def test_adv19_unsupported_language_with_require_parser_incomplete():
    """ADV-19: Unsupported language + require_parser=True -> INCOMPLETE."""
    strict = VerificationPolicy(require_parser=True, require_artifact_score=False)
    gk = Gatekeeper(policy=strict)
    res = gk.verify_code("fn main() { println!(\"hi\"); }\n", filename="main.rs")
    assert not res.is_passed
    assert res.decision_status == "INCOMPLETE"
