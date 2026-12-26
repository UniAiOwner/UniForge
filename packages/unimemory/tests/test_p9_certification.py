"""P9 tests: Per-Engine, Per-Task, Per-Tier 10-Category Certification Suite."""

from __future__ import annotations

from unimemory.graph_intelligence.certification import (
    CertificationCategory,
    CertificationVerdict,
    EngineTaskTierCertRequest,
    build_release_certification_summary,
    certify_engine_for_task_tier,
)
from unimemory.graph_intelligence.engines.contracts import EngineTaskKind


def test_deterministic_t0_t1_engines_certify_across_all_10_categories() -> None:
    reqs = [
        EngineTaskTierCertRequest(
            engine_id="unimemory-deterministic-v1",
            task_kind=EngineTaskKind.COMMON_NEIGHBORS,
            runtime_tier="T0",
            measured_p95_ms=1.2,
            measured_peak_ram_mb=4.5,
        ),
        EngineTaskTierCertRequest(
            engine_id="TemporalRuleReasoner",
            task_kind="TEMPORAL_REASONING",
            runtime_tier="T1",
            measured_p95_ms=2.1,
            measured_peak_ram_mb=8.0,
        ),
        EngineTaskTierCertRequest(
            engine_id="LightRAGPatternRetriever",
            task_kind="DOCUMENT_RETRIEVAL",
            runtime_tier="T1",
            measured_p95_ms=3.4,
            measured_peak_ram_mb=10.0,
        ),
    ]
    for r in reqs:
        rep = certify_engine_for_task_tier(r)
        assert rep.verdict == CertificationVerdict.CERTIFIED
        assert len(rep.gates) == len(CertificationCategory)
        assert all(g.passed for g in rep.gates)


def test_unprovisioned_t2_ml_engines_honestly_not_certified() -> None:
    ml_engines = [
        ("unimemory-pykeen-optional", EngineTaskKind.LINK_PREDICTION),
        ("unimemory-neogfm-optional", EngineTaskKind.LINK_PREDICTION),
        ("unimemory-tgn-optional", "TEMPORAL_REASONING"),
        ("unimemory-graphpfn-optional", EngineTaskKind.NODE_RANKING),
    ]
    for eid, task in ml_engines:
        rep = certify_engine_for_task_tier(
            EngineTaskTierCertRequest(
                engine_id=eid,
                task_kind=task,
                runtime_tier="T2",
            )
        )
        assert rep.verdict == CertificationVerdict.NOT_CERTIFIED
        assert "ENGINE_UNAVAILABLE" in rep.reason


def test_resource_budget_and_per_engine_isolation() -> None:
    # Exceeding Poco F1 1536MB RAM ceiling fails RESOURCE_BUDGET even for a T0 engine
    over_budget = certify_engine_for_task_tier(
        EngineTaskTierCertRequest(
            engine_id="unimemory-deterministic-v1",
            task_kind=EngineTaskKind.COMMON_NEIGHBORS,
            runtime_tier="T0",
            measured_peak_ram_mb=2048.0,
        )
    )
    assert over_budget.verdict == CertificationVerdict.NOT_CERTIFIED
    assert any(
        g.category == CertificationCategory.RESOURCE_BUDGET and not g.passed
        for g in over_budget.gates
    )

    # Summary keeps certified T0/T1 separate from unprovisioned T2
    summary = build_release_certification_summary(
        [
            EngineTaskTierCertRequest(
                engine_id="unimemory-deterministic-v1",
                task_kind=EngineTaskKind.COMMON_NEIGHBORS,
                runtime_tier="T0",
            ),
            EngineTaskTierCertRequest(
                engine_id="unimemory-pykeen-optional",
                task_kind=EngineTaskKind.LINK_PREDICTION,
                runtime_tier="T2",
            ),
        ]
    )
    assert summary.overall_status == "CERTIFIED_PARTIAL_OFFLINE"
    assert summary.certified_count == 1
    assert summary.not_certified_count == 1
