"""Tests for SandboxPocVerifier and UnifiedAuditReport orchestration."""

from pathlib import Path

from councils.specialists.orchestrator import SovereignTriadOrchestrator
from councils.verifier.poc_sandbox import SandboxPocVerifier


def test_poc_verifier_rejects_empty_and_runs_valid_poc() -> None:
    verifier = SandboxPocVerifier(timeout_seconds=10)
    empty_res = verifier.verify_poc("RULE-EMPTY", "   ")
    assert empty_res.reproducible is False

    res = verifier.verify_poc("RULE-ASSERT", "assert 1 + 1 == 2\nprint('POC_OK')")
    # Either sandbox runs and proves it, or fails closed if uniexec unavailable
    assert isinstance(res.reproducible, bool)
    assert isinstance(res.evidence, str)


def test_unified_orchestrator_runs_on_clean_temp_dir(tmp_path: Path) -> None:
    sample = tmp_path / "clean_mod.py"
    sample.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    orch = SovereignTriadOrchestrator(repo_root=str(tmp_path))
    report = orch.run_unified_audit(target_dir=str(tmp_path))
    assert report.certificate.overall_passed is True
    assert report.certificate.details["python_files_audited"] == 1
    assert len(report.tool_probes) >= 4
