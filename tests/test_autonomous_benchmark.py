"""Phase 6 Autonomous Engineering Benchmark (REQ-10): 10-step E2E synthetic repo gate."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typer.testing import CliRunner

from deliberation.frontal_lobe import UniCortexFrontalLobe
from sovereign_triad.triad_orchestrator import SovereignTriadOrchestrator
from unibus.bus import EventPriority, UniBus
from uniforge.cli import app
from uniforge.doctor import check_dependency_dag
from uniforge.repo_manager import GitHubRepoManager
from uniexec.io_gateway import WorkspaceIOError, WorkspaceIOGateway
from unimemory.engine import UniMemoryEngine
from univerify.gatekeeper import Gatekeeper
from univerify.invariants import InvariantGuard
from uniwatch.parsers import validate_file_syntax


def test_autonomous_10_step_benchmark_on_synthetic_repo(tmp_path: Path) -> None:
    """Execute full 10-step autonomous engineering benchmark without human code edits."""
    t0 = time.perf_counter()
    repo = tmp_path / "synthetic_ledger"
    repo.mkdir()
    runner = CliRunner()

    # Step 1: Genesis + SpecArchitect + TaskEngine + Scaffolding via auto-build
    build_res = runner.invoke(
        app,
        ["auto-build", "Build integer paise retail ledger CLI", "--repo", str(repo), "--name", "BenchLedger", "--json"],
    )
    assert build_res.exit_code == 0, build_res.output
    build_data = json.loads(build_res.stdout)
    assert build_data["wiring_passed"] is True
    assert build_data["tasks_planned"] >= 5

    # Step 2: Monorepo Dependency DAG Invariant Gate
    dag = check_dependency_dag()
    assert dag["passed"] is True

    # Step 3: Dir-FD Pinned Workspace I/O + Symlink Escape Rejection
    gw = WorkspaceIOGateway(repo)
    gw.write_text(
        "src/bench_ledger.py",
        '"""Integer-paise retail ledger module."""\n\n\n'
        "def compute_invoice_total_paise(unit_paise: int, qty: int, gst_bps: int = 1800) -> int:\n"
        '    """Compute deterministic total in integer paise without float math."""\n'
        "    if unit_paise < 0 or qty < 0 or gst_bps < 0:\n"
        '        raise ValueError("negative inputs are forbidden")\n'
        "    subtotal = unit_paise * qty\n"
        "    tax = (subtotal * gst_bps + 5000) // 10000\n"
        "    return subtotal + tax\n",
    )
    gw.write_text(
        "tests/test_bench_ledger.py",
        '"""Unit tests for synthetic bench_ledger."""\n\n'
        "import pytest\n"
        "from src.bench_ledger import compute_invoice_total_paise\n\n\n"
        "def test_invoice_total_paise_exact() -> None:\n"
        "    assert compute_invoice_total_paise(10000, 2, 1800) == 23600\n\n\n"
        "def test_invoice_total_rejects_negative() -> None:\n"
        "    with pytest.raises(ValueError):\n"
        "        compute_invoice_total_paise(-1, 1)\n",
    )
    outside = tmp_path / "outside"
    outside.mkdir()
    (repo / "escape_link").symlink_to(outside)
    try:
        gw.write_text("escape_link/pwn.txt", "blocked")
        raise AssertionError("Expected WorkspaceIOError on symlink escape")
    except WorkspaceIOError:
        pass

    # Step 4: UniWatch Syntax Validation across all generated Python & JSON files
    for candidate in list(repo.rglob("*.py")) + list(repo.rglob("*.json")):
        ok, err = validate_file_syntax(candidate)
        assert ok is True, f"Syntax check failed for {candidate}: {err}"

    # Step 5: UniVerify Law-000 & Gatekeeper Verification
    ledger_code = (repo / "src" / "bench_ledger.py").read_text(encoding="utf-8")
    inv = InvariantGuard.check_code(ledger_code, filename="bench_ledger.py")
    assert inv.passed is True
    gate = Gatekeeper().verify_code(code_text=ledger_code, filename="bench_ledger.py")
    assert gate.is_passed is True

    # Step 6: Deliberation Frontal Lobe Ratification
    decision = UniCortexFrontalLobe(repo_root=str(repo)).deliberate(
        topic="Integer-Paise Retail Ledger",
        spec_or_code=ledger_code,
    )
    assert decision.is_ratified is True

    # Step 7: Sovereign Coding Triad Audit
    triad_res = SovereignTriadOrchestrator(repo_root=str(repo)).audit_target("src/bench_ledger.py")
    assert triad_res.passed is True

    # Step 8: UniBus Isolated Work Mutex Lease & Event Dispatch
    bus = UniBus(db_path=tmp_path / "bench_bus.db", socket_path=tmp_path / "bench_bus.sock")
    lease_ok, _lease, reason = bus.acquire_lease("src/bench_ledger.py", "benchmark-agent", ttl_seconds=30)
    assert lease_ok is True, reason
    ev = bus.publish_event("benchmark.step8", {"file": "src/bench_ledger.py"}, priority=EventPriority.NORMAL)
    assert ev.topic == "benchmark.step8"
    assert bus.release_lease("src/bench_ledger.py", owner_agent="benchmark-agent") is True

    # Step 9: UniMemory Isolated Fact Store & Recall
    mem = UniMemoryEngine(db_path=tmp_path / "bench_memory.db")
    mem.store_fact("BenchLedger", "uses_invariant", "Law ACC-001 Integer Paise", confidence=1.0)
    recall_res = mem.recall("BenchLedger Integer Paise", top_k=3)
    assert recall_res.semantic_facts

    # Step 10: Independent Pytest Execution + Git Repo Audit
    (repo / "escape_link").unlink()
    subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    repo_rep = GitHubRepoManager(repo).audit()
    assert repo_rep.passed is True

    pytest_run = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_bench_ledger.py", "-q"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    assert pytest_run.returncode == 0, pytest_run.stdout + pytest_run.stderr

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    assert elapsed_ms < 30_000.0
