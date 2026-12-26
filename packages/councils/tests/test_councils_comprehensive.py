"""Comprehensive fast, deterministic unit tests for packages/councils."""

import json
import math
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from councils.contracts.models import AdapterState, CouncilRole, FindingSeverity, MCTSAction
from councils.deliberation.five_councils import SovereignCouncilsEngine
from councils.deliberation.frontal_lobe import UniCortexFrontalLobe
from councils.deliberation.mcts_planner import MCTSNode, MCTSPlanner
from councils.specialists.external_adapters import ExternalAnalyzerRunner, _is_ast_grep_binary, probe_external_tools
from councils.specialists.orchestrator import SovereignTriadOrchestrator
from councils.verifier.poc_sandbox import SandboxPocVerifier


# ---------------------------------------------------------------------------
# 1. five_councils.py & frontal_lobe.py
# ---------------------------------------------------------------------------


def test_five_councils_architecture_and_surfaces_scoring() -> None:
    engine = SovereignCouncilsEngine()

    clean_arch = "class Ledger:\n    pass\n"
    v_arch_ok = engine.evaluate_architecture_and_domain("Arch", clean_arch)
    assert v_arch_ok.council_role == CouncilRole.ARCHITECTURE_AND_DOMAIN
    assert v_arch_ok.is_ratified is True
    assert v_arch_ok.consensus_score == 0.90
    assert v_arch_ok.critiques == []

    wildcard_arch = "from foo import *\n" + "\n".join(f"class C{i}: pass" for i in range(7))
    v_arch_bad = engine.evaluate_architecture_and_domain("Arch", wildcard_arch)
    assert v_arch_bad.is_ratified is False
    assert v_arch_bad.consensus_score == 0.60
    assert len(v_arch_bad.critiques) == 2

    clean_ui = "Modifier.size(48.dp)"
    v_ui_ok = engine.evaluate_surfaces_and_interaction("UI", clean_ui)
    assert v_ui_ok.is_ratified is True
    assert v_ui_ok.consensus_score == 0.95

    bad_ui = "Modifier.size(24.dp)\nval width = 1080"
    v_ui_bad = engine.evaluate_surfaces_and_interaction("UI", bad_ui)
    assert v_ui_bad.is_ratified is False
    assert v_ui_bad.consensus_score == 0.60
    assert len(v_ui_bad.critiques) == 2


def test_five_councils_data_and_devils_advocate() -> None:
    engine = SovereignCouncilsEngine()

    clean_data = "val amount: Long = 1000L"
    assert engine.evaluate_data_and_hardware("Data", clean_data).is_ratified is True

    float_data = "val price: Double = 19.99"
    v_float = engine.evaluate_data_and_hardware("Data", float_data)
    assert v_float.is_ratified is False
    assert v_float.consensus_score == 0.60
    assert any("Law ACC-001" in c for c in v_float.critiques)

    destructive_data = "builder.fallbackToDestructiveMigration()"
    v_dest = engine.evaluate_data_and_hardware("Data", destructive_data)
    assert v_dest.is_ratified is False
    assert v_dest.consensus_score == 0.55

    over_engineered = "Factory Factory Factory Factory"
    v_risk = engine.evaluate_devils_advocate_and_risk("Risk", over_engineered)
    assert v_risk.is_ratified is False
    assert v_risk.consensus_score == 0.65
    assert len(v_risk.critiques) == 2


@pytest.mark.parametrize(
    "bad_snippet,expected_score",
    [
        ("@Suppress(\"UNUSED\")\nval x = 1", 0.55),
        ("@file:Suppress(\"ALL\")\nval x = 1", 0.55),
        ("x = 1  # " + "type: " + "ignore", 0.55),
        ("x = 1  # " + "no" + "qa", 0.55),
        ("eval('2+2')", 0.60),
        ('usesCleartextTraffic="true"', 0.70),
    ],
)
def test_five_councils_security_law000_suppression_and_veto(bad_snippet: str, expected_score: float) -> None:
    engine = SovereignCouncilsEngine()
    vote = engine.evaluate_security_and_appsec("Security", bad_snippet)
    assert vote.council_role == CouncilRole.SECURITY_AND_APPSEC
    assert vote.is_ratified is False
    assert vote.consensus_score == expected_score
    assert len(vote.critiques) >= 1


def test_five_councils_plenary_consensus_and_veto_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("councils.deliberation.frontal_lobe.UNIBUS_AVAILABLE", False)
    monkeypatch.setattr("councils.deliberation.frontal_lobe.UNIVERIFY_AVAILABLE", False)

    fl = UniCortexFrontalLobe(".")
    clean = "def ok(paise: int) -> int:\n    assert paise >= 0\n    return paise\n"
    ratified = fl.deliberate("Clean Proposal", clean)
    assert ratified.is_ratified is True
    assert len(ratified.council_votes) == 5
    assert ratified.overall_consensus_score >= 0.90

    # Trigger vetoes across >= 2 councils so ratified_count < 4
    vetoed_code = (
        "from pkg import *\n"
        "val amount: Double = 12.5\n"
        "eval('1')\n"
        "width = 1080\n"
    )
    rejected = fl.deliberate("Vetoed Proposal", vetoed_code)
    assert rejected.is_ratified is False
    assert len(rejected.final_directives) >= 3


# ---------------------------------------------------------------------------
# 2. specialists/orchestrator.py
# ---------------------------------------------------------------------------


def test_orchestrator_audit_target_single_python_pass_and_fail(tmp_path: Path) -> None:
    clean_py = tmp_path / "clean.py"
    clean_py.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    bad_py = tmp_path / "bad.py"
    bad_py.write_text("def run():\n    return eval('1+1')\n", encoding="utf-8")

    orch = SovereignTriadOrchestrator(repo_root=str(tmp_path))

    pass_cert = orch.audit_target("clean.py")
    assert pass_cert.overall_passed is True
    assert pass_cert.syntax_valid is True
    assert pass_cert.security_valid is True
    assert pass_cert.invariants_valid is True
    assert pass_cert.details["total_findings"] == 0
    assert pass_cert.details["critical_findings"] == 0

    fail_cert = orch.audit_target("bad.py")
    assert fail_cert.overall_passed is False
    assert fail_cert.invariants_valid is False
    assert fail_cert.details["critical_findings"] >= 1
    assert fail_cert.details["total_findings"] >= 1


def test_orchestrator_audit_target_kotlin_and_secrets(tmp_path: Path) -> None:
    clean_kt = tmp_path / "Clean.kt"
    clean_kt.write_text("fun paise(v: Long): Long = v\n", encoding="utf-8")

    warn_kt = tmp_path / "Warn.kt"
    warn_kt.write_text("val price: Double = 10.5\n", encoding="utf-8")

    bad_kt = tmp_path / "Bad.kt"
    bad_kt.write_text('@Suppress("ALL")\nfun broken() {\n', encoding="utf-8")

    secret_py = tmp_path / "secret.py"
    token = "gh" + "p_" + "A1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6Q7R8"
    secret_py.write_text(f'TOKEN = "{token}"\n', encoding="utf-8")

    orch = SovereignTriadOrchestrator(repo_root=str(tmp_path))

    assert orch.audit_target("Clean.kt").overall_passed is True

    warn_kt_cert = orch.audit_target("Warn.kt")
    assert warn_kt_cert.overall_passed is True
    assert warn_kt_cert.details["total_findings"] == 1
    assert warn_kt_cert.details["critical_findings"] == 0

    bad_kt_cert = orch.audit_target("Bad.kt")
    assert bad_kt_cert.overall_passed is False
    assert bad_kt_cert.details["critical_findings"] >= 1

    secret_cert = orch.audit_target("secret.py")
    assert secret_cert.security_valid is False
    assert secret_cert.overall_passed is False


def test_orchestrator_audit_target_directory_details(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "a.py").write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")
    (tmp_path / "B.kt").write_text("fun ok(): Int = 1\n", encoding="utf-8")

    monkeypatch.setattr("councils.specialists.orchestrator.probe_external_tools", lambda: [])
    monkeypatch.setattr("councils.specialists.orchestrator.UNIBUS_AVAILABLE", False)
    monkeypatch.setattr("councils.specialists.orchestrator.UNIVERIFY_AVAILABLE", False)

    orch = SovereignTriadOrchestrator(repo_root=str(tmp_path))
    cert = orch.audit_target(".", enable_deep_taint=False)
    assert cert.overall_passed is True
    assert cert.details["python_files_audited"] == 1
    assert cert.details["kotlin_files_audited"] == 1
    assert cert.details["security_files_audited"] == 2
    assert cert.details["taint_traces"] == 0


# ---------------------------------------------------------------------------
# 3. specialists/external_adapters.py
# ---------------------------------------------------------------------------


def test_is_ast_grep_binary_distinguishes_shadow_sg(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(stdout="ast-grep 0.25.0", stderr="", returncode=0),
    )
    assert _is_ast_grep_binary("/usr/local/bin/sg") is True

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(stdout="", stderr="newgrp: invalid option", returncode=1),
    )
    assert _is_ast_grep_binary("/usr/bin/sg") is False

    def raise_oserror(*a: object, **kw: object) -> None:
        raise OSError("not executable")

    monkeypatch.setattr(subprocess, "run", raise_oserror)
    assert _is_ast_grep_binary("/usr/bin/sg") is False


def test_probe_external_tools_availability_and_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda name: None)
    probes = probe_external_tools()
    assert len(probes) == 4
    assert all(p.state == AdapterState.UNAVAILABLE for p in probes)
    assert all(bool(p.reason) for p in probes)

    fake_bins = {"sg": "/usr/local/bin/sg", "semgrep": "/usr/bin/semgrep"}
    monkeypatch.setattr("shutil.which", lambda name: fake_bins.get(name))
    monkeypatch.setattr(
        "councils.specialists.external_adapters._is_ast_grep_binary",
        lambda path: path == "/usr/local/bin/sg",
    )
    probes_mixed = {p.tool_name: p for p in probe_external_tools()}
    assert probes_mixed["ast-grep"].state == AdapterState.AVAILABLE
    assert probes_mixed["ast-grep"].executable_path == "/usr/local/bin/sg"
    assert probes_mixed["semgrep"].state == AdapterState.AVAILABLE
    assert probes_mixed["gitleaks"].state == AdapterState.UNAVAILABLE
    assert probes_mixed["osv-scanner"].state == AdapterState.UNAVAILABLE


def test_external_runner_ast_grep_parsing_and_degradation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runner = ExternalAnalyzerRunner(repo_root=tmp_path)

    monkeypatch.setattr("shutil.which", lambda name: None)
    probe, findings = runner.run_ast_grep_pattern("eval($X)", "python", tmp_path)
    assert probe.state == AdapterState.UNAVAILABLE
    assert findings == []

    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/ast-grep" if name == "ast-grep" else None)
    payload = json.dumps([
        {"file": "app.py", "range": {"start": {"line": 4}}, "text": "eval(user_input)"}
    ])
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0, stdout=payload, stderr=""),
    )
    probe_ok, findings_ok = runner.run_ast_grep_pattern("eval($X)", "python", tmp_path)
    assert probe_ok.state == AdapterState.AVAILABLE
    assert len(findings_ok) == 1
    assert findings_ok[0].rule_id == "AST-GREP-PATTERN"
    assert findings_ok[0].severity == FindingSeverity.WARNING
    assert findings_ok[0].line_number == 5
    assert findings_ok[0].source_engine == "ast-grep"

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=2, stdout="", stderr="syntax error"),
    )
    probe_err, findings_err = runner.run_ast_grep_pattern("eval($X)", "python", tmp_path)
    assert probe_err.state == AdapterState.DEGRADED
    assert "exited with 2" in probe_err.reason
    assert findings_err == []


def test_external_runner_semgrep_parsing_and_degradation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runner = ExternalAnalyzerRunner(repo_root=tmp_path)

    monkeypatch.setattr("shutil.which", lambda name: None)
    probe, traces = runner.run_semgrep_taint(tmp_path)
    assert probe.state == AdapterState.UNAVAILABLE
    assert traces == []

    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/semgrep" if name == "semgrep" else None)
    semgrep_json = json.dumps({
        "results": [
            {
                "check_id": "python.lang.security.audit.eval-detected",
                "path": "api.py",
                "start": {"line": 12},
                "extra": {"message": "Detected eval()"},
            }
        ]
    })
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=1, stdout=semgrep_json, stderr=""),
    )
    probe_ok, traces_ok = runner.run_semgrep_taint(tmp_path)
    assert probe_ok.state == AdapterState.AVAILABLE
    assert len(traces_ok) == 1
    assert traces_ok[0].rule_id == "python.lang.security.audit.eval-detected"
    assert traces_ok[0].source_file == "api.py"
    assert traces_ok[0].source_line == 12
    assert traces_ok[0].engine == "semgrep"

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0, stdout="{bad-json", stderr=""),
    )
    probe_bad_json, traces_bad_json = runner.run_semgrep_taint(tmp_path)
    assert probe_bad_json.state == AdapterState.DEGRADED
    assert traces_bad_json == []


# ---------------------------------------------------------------------------
# 4. verifier/poc_sandbox.py & deliberation/mcts_planner.py
# ---------------------------------------------------------------------------


def test_poc_sandbox_fail_closed_and_mocked_execution() -> None:
    verifier = SandboxPocVerifier(timeout_seconds=5)
    verifier._engine = None
    no_engine = verifier.verify_poc("RULE-1", "assert True")
    assert no_engine.reproducible is False
    assert no_engine.sandbox_used is False
    assert no_engine.exit_code == 1
    assert "FAIL-CLOSED" in no_engine.evidence

    mock_engine = MagicMock()
    verifier._engine = mock_engine

    empty_res = verifier.verify_poc("RULE-EMPTY", "   \n")
    assert empty_res.reproducible is False
    assert empty_res.sandbox_used is False
    mock_engine.execute.assert_not_called()

    mock_engine.execute.return_value = SimpleNamespace(status="SUCCESS", stdout="PROVED\n", stderr="", error="")
    ok_res = verifier.verify_poc("RULE-OK", "print('PROVED')")
    assert ok_res.reproducible is True
    assert ok_res.sandbox_used is True
    assert ok_res.exit_code == 0
    assert ok_res.evidence == "PROVED"

    mock_engine.execute.return_value = SimpleNamespace(status="FAILED", stdout="", stderr="AssertionError", error="")
    fail_res = verifier.verify_poc("RULE-FAIL", "assert False")
    assert fail_res.reproducible is False
    assert fail_res.sandbox_used is True
    assert fail_res.exit_code == 1
    assert "AssertionError" in fail_res.evidence


def test_mcts_node_value_uct_and_child_selection() -> None:
    root = MCTSNode(action=None, depth=0)
    root.visits = 4

    c1 = MCTSNode(action=MCTSAction(action_id="a1", description="d1", expected_outcome="o1"), parent=root, depth=1)
    c1.visits = 2
    c1.cumulative_score = 1.6  # value = 0.8

    c2 = MCTSNode(action=MCTSAction(action_id="a2", description="d2", expected_outcome="o2"), parent=root, depth=1)
    root.children = [c1, c2]

    assert c1.value == pytest.approx(0.8)
    assert c2.value == 0.0
    assert c2.uct_score() == float("inf")
    expected_uct = 0.8 + 1.414 * math.sqrt(math.log(4) / 2)
    assert c1.uct_score() == pytest.approx(expected_uct)

    # Unvisited c2 must be selected first for exploration
    assert root.select_best_child() is c2


def test_mcts_planner_candidate_generation_caching_and_trajectory() -> None:
    planner = MCTSPlanner(max_depth=2, num_simulations=6)
    planner.sandbox = None

    sec_actions = planner._generate_candidate_actions("Verify JWT token auth", None, depth=1)
    assert any(a.action_id == "act-d1-sec" for a in sec_actions)

    ui_actions = planner._generate_candidate_actions("Check Compose button touch", None, depth=1)
    assert any(a.action_id == "act-d1-ui" for a in ui_actions)

    ctx_actions = planner._generate_candidate_actions("General task", "assert 1 == 1", depth=2)
    assert any(a.action_id == "act-d2-ctx" for a in ctx_actions)

    # Verify _simulate_and_evaluate scoring & caching with mocked sandbox
    mock_sb = MagicMock()
    mock_sb.execute.return_value = SimpleNamespace(status="SUCCESS")
    planner.sandbox = mock_sb
    act = MCTSAction(action_id="x", description="dx", code_patch="assert 1 == 1", expected_outcome="ok")

    s1, ok1, _ = planner._simulate_and_evaluate(act)
    s2, ok2, _ = planner._simulate_and_evaluate(act)
    assert s1 == pytest.approx(0.95)
    assert ok1 is True
    assert (s1, ok1) == (s2, ok2)
    assert mock_sb.execute.call_count == 1

    # End-to-end deterministic trajectory without real bubblewrap overhead
    planner.sandbox = None
    planner._sim_cache.clear()
    plan = planner.plan_trajectory("Verify SQLite paise migration", context_code="assert 1 == 1")
    assert plan.plan_id.startswith("plan-")
    assert len(plan.steps) >= 1
    assert plan.overall_value == pytest.approx(0.7)
    assert plan.is_sound is True
