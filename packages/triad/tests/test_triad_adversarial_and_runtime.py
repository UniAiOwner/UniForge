"""Dedicated runtime, adversarial, and failure-injection tests for Sovereign Triad (F-05)."""

from __future__ import annotations

from pathlib import Path

from sovereign_triad.models import TriadLanguage
from sovereign_triad.triad_orchestrator import SovereignTriadOrchestrator


def test_triad_language_detection_matrix(tmp_path: Path) -> None:
    orch = SovereignTriadOrchestrator(repo_root=str(tmp_path))
    assert orch.detect_language("service.py") == TriadLanguage.PYTHON
    assert orch.detect_language("Screen.kt") == TriadLanguage.KOTLIN
    assert orch.detect_language("main.rs") == TriadLanguage.RUST
    assert orch.detect_language("config.yaml") == TriadLanguage.SECURITY
    assert orch.detect_language("notes.txt") == TriadLanguage.UNKNOWN


def test_triad_fails_closed_on_missing_target(tmp_path: Path) -> None:
    orch = SovereignTriadOrchestrator(repo_root=str(tmp_path))
    report = orch.audit_target("does_not_exist.py")
    assert report.passed is False
    assert len(report.findings) >= 1


def test_triad_detects_python_and_kotlin_violations(tmp_path: Path) -> None:
    orch = SovereignTriadOrchestrator(repo_root=str(tmp_path))

    bad_kt = tmp_path / "BadInvoice.kt"
    bad_kt.write_text(
        '@Suppress("ALL")\nfun calc(amount: Double) = amount * 1.18\n',
        encoding="utf-8",
    )
    kt_report = orch.audit_target(str(bad_kt))
    assert kt_report.language == TriadLanguage.KOTLIN
    assert kt_report.passed is False
    assert len(kt_report.findings) >= 1

    clean_py = tmp_path / "clean_mod.py"
    clean_py.write_text(
        '"""Clean module."""\n\ndef add_paise(a: int, b: int) -> int:\n    return a + b\n',
        encoding="utf-8",
    )
    py_report = orch.audit_target(str(clean_py))
    assert py_report.language == TriadLanguage.PYTHON
    assert py_report.passed is True


def test_triad_detects_hardcoded_secret_in_config(tmp_path: Path) -> None:
    orch = SovereignTriadOrchestrator(repo_root=str(tmp_path))
    cfg = tmp_path / "secrets.env"
    dummy_key = "AI" + "za" + "SyDummySecretValue12345678901234567"
    cfg.write_text(f"FIREBASE_KEY={dummy_key}\n", encoding="utf-8")
    report = orch.audit_target(str(cfg))
    assert report.passed is False
    assert any("google api key" in f.message.lower() or "secret" in f.message.lower() for f in report.findings)
