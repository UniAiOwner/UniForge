"""Tests for UniReview v2: CGRizz AST Blast Radius, Unsoundness, /review & /improve actions."""

from pathlib import Path

from unireview.diff_blast import compute_blast_radius
from unireview.pr_actions import run_improve_action, run_review_action


def test_cgrizz_transitive_blast_radius_and_unsoundness(tmp_path: Path) -> None:
    (tmp_path / "core_math.py").write_text(
        "import importlib\n"
        "def compute_paise(x: int) -> int:\n"
        "    return x * 100\n"
        "def dynamic_loader(name: str):\n"
        "    return importlib.import_module(name)\n",
        encoding="utf-8",
    )
    (tmp_path / "invoice_service.py").write_text(
        "from core_math import compute_paise\n"
        "def total(x: int) -> int:\n"
        "    return compute_paise(x)\n",
        encoding="utf-8",
    )
    (tmp_path / "test_invoice.py").write_text(
        "from invoice_service import total\n"
        "def test_total():\n"
        "    assert total(2) == 200\n",
        encoding="utf-8",
    )

    blast = compute_blast_radius(tmp_path, changed_files=["core_math.py"])
    assert "compute_paise" in blast.modified_symbols
    assert "invoice_service.py" in blast.affected_dependents
    assert "test_invoice.py" in blast.affected_dependents
    assert "test_invoice.py" in blast.affected_tests
    assert any(w.pattern == "importlib.import_module" for w in blast.unsoundness_warnings)


def test_pr_review_action_passes_clean_and_flags_bad_code(tmp_path: Path) -> None:
    clean_file = tmp_path / "clean_ledger.py"
    clean_file.write_text(
        '"""Clean module."""\n'
        "def add_paise(a: int, b: int) -> int:\n"
        '    """Add two integer paise values."""\n'
        "    return a + b\n",
        encoding="utf-8",
    )
    res_ok = run_review_action(tmp_path, changed_files=["clean_ledger.py"], run_sandbox_proof=True)
    assert res_ok.passed is True
    assert res_ok.sandbox_test_proof.passed is True

    bad_file = tmp_path / "bad_ledger.py"
    bad_file.write_text(
        "def broken():\n"
        "    return eval('1+1')\n",
        encoding="utf-8",
    )
    res_bad = run_review_action(tmp_path, changed_files=["bad_ledger.py"], run_sandbox_proof=False)
    assert res_bad.passed is False
    assert any(f.severity == "CRITICAL" for f in res_bad.deterministic_findings)


def test_pr_improve_action_enforces_approval_gate(tmp_path: Path) -> None:
    target = tmp_path / "sample.py"
    target.write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    plan, cert = run_improve_action(tmp_path, target, approve=False)
    assert plan.requires_approval is True
    assert cert.status in {"AWAITING_APPROVAL", "NO_OP_STOP_RECOMMENDED"}
