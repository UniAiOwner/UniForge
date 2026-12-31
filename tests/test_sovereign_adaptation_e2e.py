"""Real cross-pillar E2E test for UniForge adaptation (no mocks)."""

from __future__ import annotations

from pathlib import Path

from councils.deliberation.frontal_lobe import UniCortexFrontalLobe
from unibus.bus import UniBus
from unigov.checkpoints import pause_milestone_checkpoint, resume_milestone_checkpoint
from uniskill.orchestration import (
    AgentSkillAssignment,
    MultiAgentOrchestrationPlan,
    bind_ownership_leases,
    release_ownership_leases,
)


def test_sovereign_adaptation_cross_pillar_e2e(tmp_path: Path) -> None:
    # 1. Councils: weak plan fails < 9.5/10, hardened plan passes >= 9.5/10
    lobe = UniCortexFrontalLobe(tmp_path)
    weak = lobe.gate_plan_execution("Quick fix", "just edit the file")
    assert weak.passed is False
    assert weak.final_score_10 < 9.5

    strong_plan = (
        "1. Security & Data: fail-closed RBAC validation, rollback checkpoint, audit log, zero float money.\n"
        "2. UX & Psychology: Loading, empty, and error states with 48dp touch targets and WCAG contrast.\n"
        "3. Domain Operator: offline retry path, clear acceptance criteria, and pytest verify command.\n"
    )
    strong = lobe.gate_plan_execution("Hardened fix", strong_plan, domain_context="retail_pos")
    assert strong.passed is True
    assert strong.final_score_10 >= 9.5

    # 2. UniSkill + UniBus: disjoint file ownership leases bind & release cleanly
    bus = UniBus(tmp_path / ".unigov" / "state.db")
    plan = MultiAgentOrchestrationPlan(
        task_id="e2e-task-1",
        valid=True,
        assignments=[
            AgentSkillAssignment(
                agent_id="agent-a",
                skill_id="s1",
                version="1.0.0",
                owns_files=["src/a.py", "src/b.py"],
                do_not_edit=["src/c.py"],
                test_command="pytest -q tests/test_a.py",
            ),
            AgentSkillAssignment(
                agent_id="agent-b",
                skill_id="s2",
                version="1.0.0",
                owns_files=["src/c.py"],
                do_not_edit=["src/a.py"],
                test_command="pytest -q tests/test_b.py",
            ),
        ],
    )
    bound = bind_ownership_leases(plan, bus=bus, base_level=1, ttl_seconds=60)
    assert bound.valid is True
    assert len(bound.assignments[0].lease_ids) == 2
    released = release_ownership_leases(bound, bus=bus)
    assert released == 3

    # 3. UniGov + UniMemory: pause & resume milestone checkpoint
    from unigov.db import get_db, init_schema

    gov_conn = get_db(tmp_path, require_init=False)
    init_schema(gov_conn)
    try:
        gov_conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, status) VALUES (?, ?, ?, ?, ?)",
            ("e2e-task-1", "TASK", "E2E Milestone Task", "Verify cross-pillar pause/resume", "IN_PROGRESS"),
        )
        gov_conn.commit()
        mem_db = tmp_path / ".unimemory" / "memory.db"
        pause_milestone_checkpoint(
            conn=gov_conn,
            task_id="e2e-task-1",
            workspace_root=tmp_path,
            milestone_id="sec4-e2e",
            next_action="Run final pytest",
            project_scope=tmp_path.name,
            memory_db_path=mem_db,
            git_head="abc1234",
        )
        resumed = resume_milestone_checkpoint(
            conn=gov_conn,
            workspace_root=tmp_path,
            milestone_id="sec4-e2e",
            project_scope=tmp_path.name,
            memory_db_path=mem_db,
            current_git_head="abc1234",
        )
        assert resumed["resumed"] is True
        assert resumed["next_action"] == "Run final pytest"
    finally:
        gov_conn.close()
