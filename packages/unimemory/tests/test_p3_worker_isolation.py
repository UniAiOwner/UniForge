"""P3.5–P3.8 Isolated Worker Protocol, Containment, Budgets, Health & Deterministic Fallback Tests."""

from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

import unimemory
from unimemory.db import run_migrations
from unimemory.graph_intelligence.contracts import GraphProjection
from unimemory.graph_intelligence.engines import (
    EngineTaskKind,
    ExecutionPolicy,
    IntelligenceRequest,
    IsolatedWorkerManager,
    WorkerExecutionError,
)
from unimemory.graph_intelligence.projection.builder import GraphProjectionBuilder


def _sample_projection(tmp_path: Path) -> GraphProjection:
    db_path = tmp_path / "p3_worker.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    run_migrations(conn)
    rows = [
        ("f1", "Alice", "works_with", "Bob", 0.95, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-1", "verified"),
        ("f2", "Carol", "works_with", "Bob", 0.92, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-2", "verified"),
        ("f3", "Alice", "works_with", "Dave", 0.90, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-3", "verified"),
        ("f4", "Carol", "works_with", "Dave", 0.88, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-4", "verified"),
    ]
    conn.executemany(
        """
        INSERT INTO semantic_triplets (
            fact_id, subject, predicate, object, confidence,
            valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    conn.close()
    return GraphProjectionBuilder.build_global(db_path)


def test_live_isolated_worker_health_and_prediction(tmp_path: Path) -> None:
    mgr = IsolatedWorkerManager()
    health = mgr.health_check()
    assert health.healthy is True
    assert health.pid is not None and health.pid > 0

    proj = _sample_projection(tmp_path)
    alice = next(n for n in proj.nodes if n.display_name == "Alice")
    carol = next(n for n in proj.nodes if n.display_name == "Carol")
    req = IntelligenceRequest(
        request_id="req-live-1",
        task=EngineTaskKind.COMMON_NEIGHBORS,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
        source_node_id=alice.node_id,
        policy=ExecutionPolicy(timeout_ms=5000, max_memory_mb=256, allow_fallback=False),
    )
    res = mgr.predict(req, proj)
    assert res.fallback_used is False
    assert len(res.candidates) == 1
    assert res.candidates[0].target_node_id == carol.node_id
    assert len(res.candidates[0].evidence) >= 2


def test_worker_timeout_kills_runaway_and_falls_back(tmp_path: Path) -> None:
    slow_script = tmp_path / "slow_worker.py"
    slow_script.write_text("import time\ntime.sleep(5.0)\n", encoding="utf-8")
    mgr = IsolatedWorkerManager(worker_command=[sys.executable, str(slow_script)])

    proj = _sample_projection(tmp_path)
    alice = next(n for n in proj.nodes if n.display_name == "Alice")
    req = IntelligenceRequest(
        request_id="req-timeout-1",
        task=EngineTaskKind.ADAMIC_ADAR,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
        source_node_id=alice.node_id,
        policy=ExecutionPolicy(timeout_ms=100, allow_fallback=True),
    )
    res = mgr.predict(req, proj)
    assert res.fallback_used is True
    assert any("TIMED_OUT" in w for w in res.warnings)
    assert len(res.candidates) == 1


def test_worker_crash_recovers_with_fallback_and_respects_fail_closed(tmp_path: Path) -> None:
    crash_script = tmp_path / "crash_worker.py"
    crash_script.write_text("import sys\nsys.stderr.write('boom')\nsys.exit(2)\n", encoding="utf-8")
    mgr = IsolatedWorkerManager(worker_command=[sys.executable, str(crash_script)])

    proj = _sample_projection(tmp_path)
    alice = next(n for n in proj.nodes if n.display_name == "Alice")
    req_fb = IntelligenceRequest(
        request_id="req-crash-fb",
        task=EngineTaskKind.RESOURCE_ALLOCATION,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
        source_node_id=alice.node_id,
        policy=ExecutionPolicy(timeout_ms=2000, allow_fallback=True),
    )
    res = mgr.predict(req_fb, proj)
    assert res.fallback_used is True
    assert any("CRASHED" in w for w in res.warnings)
    assert len(res.candidates) == 1

    req_strict = req_fb.model_copy(
        update={
            "request_id": "req-crash-strict",
            "policy": ExecutionPolicy(timeout_ms=2000, allow_fallback=False),
        }
    )
    with pytest.raises(WorkerExecutionError) as exc_info:
        mgr.predict(req_strict, proj)
    assert exc_info.value.status == "CRASHED"


def test_worker_resource_limit_enforcement_in_subprocess(tmp_path: Path) -> None:
    if sys.platform == "win32":
        pytest.skip("RLIMIT_AS is POSIX-only")
    unimemory_src = str(Path(unimemory.__file__).resolve().parents[1])
    proc = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            (
                "import resource, sys; sys.path.insert(0, sys.argv[1]); "
                "from unimemory.graph_intelligence.engines.worker_protocol import apply_worker_resource_limits; "
                "apply_worker_resource_limits(max_memory_mb=512, timeout_ms=3000); "
                "soft_as, _ = resource.getrlimit(resource.RLIMIT_AS); "
                "assert soft_as <= 512 * 1024 * 1024, soft_as"
            ),
            unimemory_src,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
