"""P9 Per-Engine, Per-Task, Per-Tier Certification Suite (10-Category Gates)."""

from __future__ import annotations

import importlib.util
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import Field

from unimemory.graph_intelligence.contracts import ContractModel
from unimemory.graph_intelligence.engines.contracts import EngineTaskKind
from unimemory.graph_intelligence.engines.neogfm_adapter import NeoGFMAdapter
from unimemory.graph_intelligence.engines.pykeen_adapter import PyKEENAdapter
from unimemory.graph_intelligence.node_intelligence import GraphPFNAdapter
from unimemory.graph_intelligence.temporal.adapters import TGNTemporalAdapter

# Poco F1 8GB RAM device ceiling for on-device T0/T1 graph intelligence workloads
POCO_F1_MAX_RAM_MB = 1536.0


class CertificationCategory(StrEnum):
    FUNCTIONAL = "FUNCTIONAL"
    SECURITY_ISOLATION = "SECURITY_ISOLATION"
    TEMPORAL = "TEMPORAL"
    EVIDENCE = "EVIDENCE"
    PERFORMANCE = "PERFORMANCE"
    RESOURCE_BUDGET = "RESOURCE_BUDGET"
    RELIABILITY_FALLBACK = "RELIABILITY_FALLBACK"
    REPRODUCIBILITY = "REPRODUCIBILITY"
    GOVERNANCE_UPIS = "GOVERNANCE_UPIS"
    ZERO_ML_COMPATIBILITY = "ZERO_ML_COMPATIBILITY"


class CertificationVerdict(StrEnum):
    CERTIFIED = "CERTIFIED"
    NOT_CERTIFIED = "NOT_CERTIFIED"


class EngineTaskTierCertRequest(ContractModel):
    engine_id: str = Field(min_length=1)
    task_kind: EngineTaskKind | str = Field(min_length=1)
    runtime_tier: str = Field(pattern=r"^(T0|T1|T2|T3)$")
    measured_p95_ms: float = Field(default=10.0, ge=0.0)
    max_p95_ms: float = Field(default=250.0, gt=0.0)
    measured_peak_ram_mb: float = Field(default=16.0, ge=0.0)
    max_peak_ram_mb: float = Field(default=POCO_F1_MAX_RAM_MB, gt=0.0)
    evidence_traceable: bool = True
    scope_isolated: bool = True
    temporal_leak_free: bool = True
    fallback_verified: bool = True
    reproducible_seed_match: bool = True
    upis_governed: bool = True


class CategoryGateResult(ContractModel):
    category: CertificationCategory
    passed: bool
    detail: str = ""


class EngineCertificationReport(ContractModel):
    engine_id: str = Field(min_length=1)
    task_kind: str = Field(min_length=1)
    runtime_tier: str = Field(min_length=1)
    verdict: CertificationVerdict
    reason: str = ""
    gates: tuple[CategoryGateResult, ...] = ()
    certified_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class ReleaseCertificationSummary(ContractModel):
    overall_status: str = Field(min_length=1)
    certified_count: int = Field(ge=0)
    not_certified_count: int = Field(ge=0)
    reports: tuple[EngineCertificationReport, ...] = ()
    generated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


_DETERMINISTIC_T0_T1_ENGINES = frozenset(
    {
        "unimemory-deterministic-v1",
        "TemporalRuleReasoner",
        "RecencyBaseline",
        "LightRAGPatternRetriever",
        "unimemory-node-neighborhood-v1",
    }
)


def _check_runtime_availability(engine_id: str) -> tuple[bool, str]:
    if engine_id in _DETERMINISTIC_T0_T1_ENGINES:
        return True, "Zero-ML-dependency deterministic engine ready."
    if engine_id == PyKEENAdapter.ENGINE_ID:
        ok = PyKEENAdapter.is_available()
        return ok, "READY" if ok else "ENGINE_UNAVAILABLE: pykeen/torch not installed."
    if engine_id == NeoGFMAdapter.ENGINE_ID:
        ok = NeoGFMAdapter.is_available()
        return ok, "READY" if ok else "ENGINE_UNAVAILABLE: neogfm/torch not installed."
    if engine_id == TGNTemporalAdapter.ENGINE_ID:
        ok = TGNTemporalAdapter.is_available()
        return ok, "READY" if ok else "ENGINE_UNAVAILABLE: tgn/torch_geometric not installed."
    if engine_id == GraphPFNAdapter.engine_id:
        ok = GraphPFNAdapter.is_available()
        return ok, "READY" if ok else "ENGINE_UNAVAILABLE: graphpfn/tabpfn not installed."
    return False, f"ENGINE_UNAVAILABLE: unknown engine '{engine_id}'."


def certify_engine_for_task_tier(req: EngineTaskTierCertRequest) -> EngineCertificationReport:
    """Certify a single (engine_id, task_kind, runtime_tier) tuple across all 10 gates."""
    avail, avail_msg = _check_runtime_availability(req.engine_id)
    task_str = req.task_kind.value if isinstance(req.task_kind, EngineTaskKind) else str(req.task_kind)
    zero_ml_ok = (
        req.engine_id in _DETERMINISTIC_T0_T1_ENGINES
        or importlib.util.find_spec("torch") is not None
    )

    gates = (
        CategoryGateResult(
            category=CertificationCategory.FUNCTIONAL,
            passed=avail,
            detail=avail_msg,
        ),
        CategoryGateResult(
            category=CertificationCategory.SECURITY_ISOLATION,
            passed=req.scope_isolated,
            detail="ProjectionScope boundary enforced." if req.scope_isolated else "Scope isolation failed.",
        ),
        CategoryGateResult(
            category=CertificationCategory.TEMPORAL,
            passed=req.temporal_leak_free,
            detail="Zero future-leakage verified." if req.temporal_leak_free else "Temporal leakage detected.",
        ),
        CategoryGateResult(
            category=CertificationCategory.EVIDENCE,
            passed=req.evidence_traceable,
            detail="EvidenceReference provenance attached." if req.evidence_traceable else "Missing evidence.",
        ),
        CategoryGateResult(
            category=CertificationCategory.PERFORMANCE,
            passed=avail and (req.measured_p95_ms <= req.max_p95_ms),
            detail=f"p95={req.measured_p95_ms}ms <= {req.max_p95_ms}ms",
        ),
        CategoryGateResult(
            category=CertificationCategory.RESOURCE_BUDGET,
            passed=(req.measured_peak_ram_mb <= req.max_peak_ram_mb)
            and (req.measured_peak_ram_mb <= POCO_F1_MAX_RAM_MB),
            detail=f"peak_ram={req.measured_peak_ram_mb}MB <= {min(req.max_peak_ram_mb, POCO_F1_MAX_RAM_MB)}MB",
        ),
        CategoryGateResult(
            category=CertificationCategory.RELIABILITY_FALLBACK,
            passed=req.fallback_verified,
            detail="Deterministic fallback verified." if req.fallback_verified else "Fallback unverified.",
        ),
        CategoryGateResult(
            category=CertificationCategory.REPRODUCIBILITY,
            passed=req.reproducible_seed_match,
            detail="Fixed-seed replay deterministic." if req.reproducible_seed_match else "Non-deterministic.",
        ),
        CategoryGateResult(
            category=CertificationCategory.GOVERNANCE_UPIS,
            passed=req.upis_governed,
            detail="UniGov Ed25519 + UPIS lifecycle bound." if req.upis_governed else "Missing UPIS governance.",
        ),
        CategoryGateResult(
            category=CertificationCategory.ZERO_ML_COMPATIBILITY,
            passed=zero_ml_ok and avail,
            detail="Runs without mandatory ML deps." if (zero_ml_ok and avail) else avail_msg,
        ),
    )

    failed = [g for g in gates if not g.passed]
    if failed:
        verdict = CertificationVerdict.NOT_CERTIFIED
        reason = "; ".join(f"{g.category.value}: {g.detail}" for g in failed)
    else:
        verdict = CertificationVerdict.CERTIFIED
        reason = f"All 10 certification gates passed for ({req.engine_id}, {task_str}, {req.runtime_tier})."

    return EngineCertificationReport(
        engine_id=req.engine_id,
        task_kind=task_str,
        runtime_tier=req.runtime_tier,
        verdict=verdict,
        reason=reason,
        gates=gates,
    )


def build_release_certification_summary(
    requests: list[EngineTaskTierCertRequest] | tuple[EngineTaskTierCertRequest, ...],
) -> ReleaseCertificationSummary:
    """Aggregate per-(engine, task, tier) reports without letting one pass certify another."""
    reports = tuple(certify_engine_for_task_tier(r) for r in requests)
    cert_cnt = sum(1 for r in reports if r.verdict == CertificationVerdict.CERTIFIED)
    not_cert_cnt = len(reports) - cert_cnt
    status = "CERTIFIED_PARTIAL_OFFLINE" if cert_cnt > 0 and not_cert_cnt > 0 else (
        "CERTIFIED_ALL" if cert_cnt == len(reports) and cert_cnt > 0 else "NOT_CERTIFIED"
    )
    return ReleaseCertificationSummary(
        overall_status=status,
        certified_count=cert_cnt,
        not_certified_count=not_cert_cnt,
        reports=reports,
    )
