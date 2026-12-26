"""Tests for Python, Kotlin, Security specialists and external SOTA probes."""

from pathlib import Path

from councils.contracts.models import AdapterState
from councils.specialists.external_adapters import probe_external_tools
from councils.specialists.kotlin_ast import KotlinSpecialist
from councils.specialists.python_ast import PythonSpecialist
from councils.specialists.security_audit import SecuritySpecialist
from councils.specialists.taint_opengrep import OpengrepTaintAdapter


def test_python_specialist_catches_blocking_async_and_law000() -> None:
    spec = PythonSpecialist()
    bad_code = (
        "import time\n"
        "async def fetch():\n"
        "    time.sleep(1)\n"
        "try:\n"
        "    eval('1+1')\n"
        "except Exception:\n"
        "    pass\n"
    )
    rep = spec.audit_code(bad_code, "bad.py")
    assert not rep.passed
    rule_ids = {f.rule_id for f in rep.findings}
    assert "PY-ASYNC-BLOCKING-001" in rule_ids
    assert "LAW-000-UNSAFE-EXEC" in rule_ids
    assert "LAW-000-SILENT-PASS" in rule_ids


def test_kotlin_specialist_ignores_comments_and_catches_real_violations() -> None:
    spec = KotlinSpecialist()
    kt_code = (
        "// @Suppress(\"UNUSED\") should be ignored in comment\n"
        "val note = \"val price: Double = 1.0\"\n"
        "val amount: Double = 19.99\n"
        "fun test() { Thread.sleep(10) }\n"
    )
    rep = spec.audit_code(kt_code, "InvoiceCalc.kt")
    assert not rep.passed
    rule_ids = [f.rule_id for f in rep.findings]
    assert "LAW-000-ZERO-SUPPRESS" not in rule_ids
    assert "LAW-ACC-001-FLOAT-MONEY" in rule_ids
    assert "KT-THREAD-SLEEP-BLOCKING" in rule_ids


def test_kotlin_delimiter_balance_detects_unclosed_brace() -> None:
    spec = KotlinSpecialist()
    rep = spec.audit_code("fun broken() { val x = 1\n", "Broken.kt")
    assert not rep.passed
    assert any(f.rule_id == "KT-DELIMITER-CORRUPT" for f in rep.findings)


def test_security_specialist_z3_and_secret_scan() -> None:
    sec = SecuritySpecialist()
    z3_ok = sec.verify_financial_non_negative_balance(initial_balance=100, debit_amount=40, credit_amount=20)
    assert z3_ok.invariant_proved is True

    z3_bad = sec.verify_financial_non_negative_balance(initial_balance=10, debit_amount=50, credit_amount=0)
    assert z3_bad.invariant_proved is False

    token = "gh" + "p_" + "A1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6Q7R8"
    scan = sec.scan_secrets(f'TOKEN = "{token}"', "cfg.py")
    assert scan.safe is False
    assert len(scan.secrets_found) >= 1


def test_external_probes_and_opengrep_degrade_honestly(tmp_path: Path) -> None:
    probes = probe_external_tools()
    names = {p.tool_name for p in probes}
    assert {"ast-grep", "semgrep", "gitleaks", "osv-scanner"} <= names
    for p in probes:
        assert p.state in (AdapterState.AVAILABLE, AdapterState.UNAVAILABLE, AdapterState.DEGRADED)

    (tmp_path / "sample.py").write_text("def ok():\n    return 1\n", encoding="utf-8")
    opengrep = OpengrepTaintAdapter(tmp_path)
    og_probe, traces = opengrep.analyze_cross_file_taint(tmp_path)
    assert og_probe.tool_name == "opengrep"
    assert isinstance(traces, list)
