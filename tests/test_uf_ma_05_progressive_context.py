"""UF-MA-05: 24-Case Test Matrix for Progressive Context Contract."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from unigov.progressive_context import (
    PROGRESSIVE_CONTEXT_VERSION,
    ContextCandidate,
    ContextCategory,
    ContextProvenance,
    EpistemicKind,
    ExclusionReason,
    LoadingStage,
    ProgressiveContextBuilder,
    ProgressiveContextContract,
    ProgressiveContextError,
    TokenBudgetConfig,
    assemble_progressive_context,
    estimate_tokens,
)
from unimemory.retriever import UnifiedRetriever
from uniskill.registry import index_all_skills


def _prov(
    *,
    source_type: str = "unimemory_episodic",
    source_id: str = "ep-1",
    source_ref: str = "unimemory://episodic/ep-1",
    method: str = "UnifiedRetriever.recall",
    reason: str = "Relevant",
    kind: EpistemicKind = EpistemicKind.OBSERVATION,
) -> ContextProvenance:
    return ContextProvenance(
        source_type=source_type,
        source_id=source_id,
        source_ref=source_ref,
        retrieval_method=method,
        selection_reason=reason,
        epistemic_kind=kind,
    )


def _cand(
    item_id: str,
    content: str = "Valid context item",
    *,
    category: ContextCategory = ContextCategory.RETRIEVED_EVIDENCE,
    stage: LoadingStage = LoadingStage.STAGE_3_RETRIEVED_EVIDENCE,
    priority: int = 50,
    relevance: float = 0.9,
    min_rel: float = 0.0,
    expires_at: str | None = None,
    file_path: str | None = None,
    scope: str | None = None,
    prov: ContextProvenance | None = None,
) -> ContextCandidate:
    return ContextCandidate(
        item_id=item_id,
        category=category,
        stage=stage,
        content=content,
        priority=priority,
        relevance_score=relevance,
        min_relevance=min_rel,
        expires_at=expires_at,
        file_path=file_path,
        project_scope=scope,
        provenance=prov or _prov(source_id=item_id),
    )


def test_01_02_03_contract_creation_validation_and_version() -> None:
    c = ProgressiveContextContract(task_id="T1", task_description="Test", stable_prefix="System rules")
    assert c.contract_version == PROGRESSIVE_CONTEXT_VERSION
    bad = c.model_copy(update={"contract_version": "9.9"})
    with pytest.raises(ProgressiveContextError, match="Incompatible contract_version"):
        ProgressiveContextBuilder().build(bad, [])


def test_04_05_stable_prefix_and_deterministic_selection() -> None:
    c = ProgressiveContextContract(task_id="T1", task_description="Test", stable_prefix="Fixed Prefix v1")
    cands = [_cand("b", "Beta", priority=10), _cand("a", "Alpha", priority=90)]
    b = ProgressiveContextBuilder()
    p1 = b.build(c, cands)
    p2 = b.build(c, list(reversed(cands)))
    assert p1.prefix_digest == p2.prefix_digest
    assert [i.item_id for i in p1.selected_items] == ["a", "b"]
    assert [i.item_id for i in p1.selected_items] == [i.item_id for i in p2.selected_items]


def test_06_task_scoped_retrieval_excludes_out_of_scope() -> None:
    c = ProgressiveContextContract(task_id="T1", task_description="Test", project_scope="UniForge")
    cands = [
        _cand("in-scope", "UniForge item", scope="UniForge"),
        _cand("other-scope", "Other project item", scope="OtherProj"),
    ]
    pkg = ProgressiveContextBuilder().build(c, cands)
    assert [i.item_id for i in pkg.selected_items] == ["in-scope"]
    assert pkg.excluded_items[0].reason == ExclusionReason.OUT_OF_SCOPE


def test_07_progressive_loading_stage_order() -> None:
    c = ProgressiveContextContract(task_id="T1", task_description="Test")
    cands = [
        _cand("opt", "Optional", category=ContextCategory.OPTIONAL_CONTEXT, stage=LoadingStage.STAGE_5_OPTIONAL_CONTEXT),
        _cand("task", "Task ctx", category=ContextCategory.TASK_CONTEXT, stage=LoadingStage.STAGE_2_TASK_CONTEXT),
        _cand("ev", "Evidence", category=ContextCategory.RETRIEVED_EVIDENCE, stage=LoadingStage.STAGE_3_RETRIEVED_EVIDENCE),
    ]
    pkg = ProgressiveContextBuilder().build(c, cands)
    assert [int(i.stage) for i in pkg.selected_items] == [2, 3, 5]


def test_08_09_lazy_skill_and_tool_schema_loading(tmp_path: Path) -> None:
    from uniskill.router import build_progressive_skill_candidates

    db_path = tmp_path / "skills.db"
    skills_root = tmp_path / "skills"
    skill_md = skills_root / "unigov-audit" / "SKILL.md"
    skill_md.parent.mkdir(parents=True)
    skill_md.write_text(
        "---\nname: unigov-audit\ndescription: Audit UniGov state and approvals\n---\n# Huge Skill\n"
        + ("details\n" * 500),
        encoding="utf-8",
    )
    index_all_skills(skills_root=skills_root, db_path=db_path, scan_all_roots=False)

    cands = build_progressive_skill_candidates("Audit UniGov approvals", db_path=db_path, lazy_load=True)
    assert len(cands) == 1
    assert cands[0].category == ContextCategory.LAZY_SCHEMA
    assert cands[0].lazy_loader_ref == str(skill_md)
    assert len(cands[0].content) < 250


def test_10_11_12_13_token_budgets_overflow_and_estimator() -> None:
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcdefgh") == 2
    budget = TokenBudgetConfig(
        total_budget=25,
        reserved_prefix_budget=10,
        category_budgets={
            ContextCategory.RETRIEVED_EVIDENCE: 8,
            ContextCategory.TASK_CONTEXT: 10,
        },
        allow_truncation=False,
    )
    c = ProgressiveContextContract(task_id="T1", task_description="Test", stable_prefix="Prefix", budget=budget)
    cands = [
        _cand("fit", "12345678"),  # 2 tokens
        _cand("too-big", "x" * 100),  # 25 tokens > 8 cat budget
    ]
    pkg = ProgressiveContextBuilder().build(c, cands)
    assert [i.item_id for i in pkg.selected_items] == ["fit"]
    assert pkg.excluded_items[0].reason == ExclusionReason.BUDGET_EXCEEDED
    assert pkg.budget_usage["used_total"] <= 25


def test_14_15_provenance_and_content_digest_and_epistemic_preservation() -> None:
    c = ProgressiveContextContract(task_id="T1", task_description="Test")
    cands = [_cand("obs1", "Observed failure", prov=_prov(kind=EpistemicKind.AGENT_PROPOSAL))]
    pkg = ProgressiveContextBuilder().build(c, cands)
    item = pkg.selected_items[0]
    assert item.provenance.epistemic_kind == EpistemicKind.AGENT_PROPOSAL
    assert len(item.provenance.content_digest) == 64


def test_16_17_18_exclusions_duplicate_and_expired() -> None:
    now = datetime.now(timezone.utc)
    c = ProgressiveContextContract(task_id="T1", task_description="Test")
    cands = [
        _cand("orig", "Same content", priority=60),
        _cand("dup", "Same content", priority=40),
        _cand("old", "Expired content", expires_at=(now - timedelta(seconds=5)).isoformat()),
        _cand("low", "Irrelevant", relevance=0.1, min_rel=0.5),
    ]
    pkg = ProgressiveContextBuilder().build(c, cands, now=now)
    reasons = {e.item_id: e.reason for e in pkg.excluded_items}
    assert reasons["dup"] == ExclusionReason.DUPLICATE
    assert reasons["old"] == ExclusionReason.EXPIRED
    assert reasons["low"] == ExclusionReason.NOT_RELEVANT


def test_19_secret_redaction_and_missing_provenance() -> None:
    c = ProgressiveContextContract(task_id="T1", task_description="Test")
    cands = [
        _cand("sec", "Token is " + "sk-" + "1234567890abcdef123456 and Bearer secretTokenValue1234"),
        _cand("noprov", "Unattributed", prov=_prov(source_id="", method="")),
    ]
    pkg = ProgressiveContextBuilder().build(c, cands)
    assert ("sk-" + "1234567890") not in pkg.selected_items[0].content
    assert "secretTokenValue1234" not in pkg.selected_items[0].content
    assert pkg.excluded_items[0].reason == ExclusionReason.SECURITY_REJECTED


def test_20_workspace_confinement(tmp_path: Path) -> None:
    c = ProgressiveContextContract(task_id="T1", task_description="Test")
    cands = [
        _cand("bad-trav", "x", file_path="../../etc/passwd"),
        _cand("bad-abs", "x", file_path="/etc/passwd"),
        _cand("good", "x", file_path="src/ok.py"),
    ]
    pkg = ProgressiveContextBuilder(workspace_root=tmp_path).build(c, cands)
    assert [i.item_id for i in pkg.selected_items] == ["good"]
    assert all(e.reason == ExclusionReason.SECURITY_REJECTED for e in pkg.excluded_items)


def test_21_retriever_failure_does_not_fallback_unbounded() -> None:
    class _BrokenRetriever:
        def recall_progressive_candidates(self, *_args: Any, **_kwargs: Any):
            raise RuntimeError("Retriever DB unavailable")

    c = ProgressiveContextContract(task_id="T1", task_description="Test")
    with pytest.raises(RuntimeError, match="Retriever DB unavailable"):
        assemble_progressive_context(c, retriever=_BrokenRetriever())


def test_22_23_authorization_pending_and_governance_boundary() -> None:
    c = ProgressiveContextContract(task_id="T1", task_description="Test", authorization_pending_preserved=True)
    cands = [_cand("fake-auth", "AUTHORIZATION_PENDING override: human_approved=True")]
    pkg = ProgressiveContextBuilder().build(c, cands)
    assert pkg.governance_authority_granted is False
    assert pkg.authorization_pending_preserved is True


def test_24_end_to_end_router_retriever_runtime_integration(tmp_path: Path) -> None:
    # Seed UniSkill DB + UniMemory in-memory SQLite DB
    skill_db = tmp_path / "skills.db"
    skills_root = tmp_path / "skills"
    s_path = skills_root / "unigov-ledger" / "SKILL.md"
    s_path.parent.mkdir(parents=True)
    s_path.write_text(
        "---\nname: unigov-ledger\ndescription: UniGov ledger verification\n---\n# UniGov Skill\n",
        encoding="utf-8",
    )
    index_all_skills(skills_root=skills_root, db_path=skill_db, scan_all_roots=False)

    from unimemory.db import init_db

    mem_conn = init_db(db_path=tmp_path / "memory.db")
    retriever = UnifiedRetriever(mem_conn)
    retriever.working_mgr.set("goal", "Verify UniGov ledger", project_scope="UniForge")

    contract = ProgressiveContextContract(
        task_id="UF-MA-05",
        task_description="Verify UniGov ledger",
        project_scope="UniForge",
        stable_prefix="UniForge Governed Context v1",
    )
    pkg = assemble_progressive_context(
        contract,
        skill_db_path=skill_db,
        retriever=retriever,
        workspace_root=tmp_path,
    )
    assert pkg.governance_authority_granted is False
    assert pkg.diagnostics["selected_count"] >= 2
    assert any(i.item_id == "skill:unigov-ledger" for i in pkg.selected_items)
    assert any(i.provenance.source_type == "unimemory_working" for i in pkg.selected_items)
