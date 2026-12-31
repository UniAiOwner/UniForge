"""Tests for disjoint file-ownership validation and leveled UniBus lease binding/release."""

from __future__ import annotations

from pathlib import Path

from unibus.bus import UniBus
from uniskill.orchestration import (
    AgentSkillAssignment,
    MultiAgentOrchestrationPlan,
    bind_ownership_leases,
    release_ownership_leases,
    validate_disjoint_file_ownership,
)


def test_validate_disjoint_file_ownership_detects_overlap_and_do_not_edit() -> None:
    a1 = AgentSkillAssignment(
        agent_id="agent-a",
        skill_id="skill-1",
        version="1.0.0",
        owns_files=["./src/mod_a.py"],
        do_not_edit=["src/shared.py"],
    )
    a2 = AgentSkillAssignment(
        agent_id="agent-b",
        skill_id="skill-2",
        version="1.0.0",
        owns_files=["src/mod_b.py"],
    )
    assert validate_disjoint_file_ownership([a1, a2]) == []

    a2_overlap = a2.model_copy(update={"owns_files": ["src/mod_a.py"]})
    conflicts = validate_disjoint_file_ownership([a1, a2_overlap])
    assert len(conflicts) == 1
    assert "mod_a.py" in conflicts[0]

    a1_forbidden = a1.model_copy(update={"owns_files": ["src/shared.py"]})
    self_conflicts = validate_disjoint_file_ownership([a1_forbidden])
    assert len(self_conflicts) == 1
    assert "do_not_edit" in self_conflicts[0]


def test_bind_and_release_ownership_leases_with_rollback(tmp_path: Path) -> None:
    bus = UniBus(db_path=tmp_path / "unibus.db", socket_path=tmp_path / "unibus.sock")

    plan1 = MultiAgentOrchestrationPlan(
        task_id="TASK-101",
        valid=True,
        assignments=[
            AgentSkillAssignment(
                agent_id="agent-1",
                skill_id="py-core",
                version="1.0.0",
                owns_files=["src/z_last.py", "src/a_first.py"],
                do_not_edit=["packages/univerify/gatekeeper.py"],
                test_command="pytest -q tests/test_a.py",
            ),
            AgentSkillAssignment(
                agent_id="agent-2",
                skill_id="py-tests",
                version="1.0.0",
                owns_files=["tests/test_a.py"],
            ),
        ],
    )

    bound = bind_ownership_leases(plan1, bus=bus, base_level=1, ttl_seconds=60)
    assert bound.valid is True
    assert bound.assignments[0].lease_ids == ["file:src/a_first.py", "file:src/z_last.py"]
    assert bound.assignments[1].lease_ids == ["file:tests/test_a.py"]

    # Second plan tries to claim an uncontested file AND a file already held by agent-1:
    # must fail and roll back the uncontested lease cleanly.
    plan2 = MultiAgentOrchestrationPlan(
        task_id="TASK-102",
        valid=True,
        assignments=[
            AgentSkillAssignment(
                agent_id="agent-3",
                skill_id="py-other",
                version="1.0.0",
                owns_files=["src/brand_new.py", "src/a_first.py"],
            ),
        ],
    )
    failed_bind = bind_ownership_leases(plan2, bus=bus, base_level=1, ttl_seconds=60)
    assert failed_bind.valid is False
    assert failed_bind.assignments[0].lease_ids == []
    assert any("a_first.py" in c for c in failed_bind.conflicts)

    # Verify rollback: agent-4 can immediately acquire src/brand_new.py
    ok_new, _, _ = bus.acquire_lease("file:src/brand_new.py", owner_agent="agent-4", ttl_seconds=30)
    assert ok_new is True
    assert bus.release_lease("file:src/brand_new.py", owner_agent="agent-4") is True

    # Release plan1 leases
    released_count = release_ownership_leases(bound, bus=bus)
    assert released_count == 3

    # Verify agent-3 can now acquire src/a_first.py
    ok_after, _, _ = bus.acquire_lease("file:src/a_first.py", owner_agent="agent-3", ttl_seconds=30)
    assert ok_after is True
