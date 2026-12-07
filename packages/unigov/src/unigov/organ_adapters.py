"""Confined adapters wrapping the 5 canonical UniGov cognitive organs.

Every adapter:
- Enforces U0 workspace path confinement (`resolve_confined_path`).
- Accepts an `OrganInvocationEnvelope` and returns an `OrganResponseEnvelope`.
- Emits categorized `OrganEvidenceItem` records (`OBSERVATION`, `ANALYSIS`, `RECOMMENDATION`)
  and never mutates `tasks.status` or claims authoritative task completion.
"""

from __future__ import annotations

import time
from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from unigov.auto_deliberation import AutoDeliberationOrchestrator
from unigov.cartography import ArchitectureCartographer
from unigov.organ_contracts import (
    EvidenceCategory,
    OrganCapabilitySpec,
    OrganEvidenceItem,
    OrganInvocationEnvelope,
    OrganRegistrationSpec,
    OrganResponseEnvelope,
    OrganResponseStatus,
    OrganSideEffect,
)
from unigov.organ_registry import OrganRegistry
from unigov.path_confinement import (
    PathConfinementError,
    get_root_identity,
    resolve_confined_path,
)
from unigov.reflexive_learner import ErrorCategory, ReflexiveLearner
from unigov.screen_intel import ScreenIntelligenceScanner
from unigov.vision_anchor import VisionAnchorAuditor


def _to_json_safe(value: Any) -> Any:
    """Convert dataclasses, Enums, Paths, and nested structures to JSON-safe types."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if is_dataclass(value) and not isinstance(value, type):
        return _to_json_safe(asdict(value))
    if isinstance(value, dict):
        return {str(k): _to_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_json_safe(v) for v in value]
    return str(value)


class BaseOrganAdapter:
    """Shared lifecycle, confinement, and error-envelope helper for all 5 organs."""

    def __init__(self, workspace_root: Path | str, spec: OrganRegistrationSpec) -> None:
        self._workspace_root = Path(workspace_root).resolve()
        self._root_identity = get_root_identity(self._workspace_root)
        self._spec = spec
        self._initialized = False

    @property
    def spec(self) -> OrganRegistrationSpec:
        return self._spec

    def initialize(self) -> None:
        self._initialized = True

    def shutdown(self) -> None:
        self._initialized = False

    def health_check(self) -> dict[str, Any]:
        return {
            "organ_id": self._spec.organ_id,
            "initialized": self._initialized,
            "workspace_root": str(self._workspace_root),
        }

    def _confine_target(self, raw_path: str | None, *, allow_internal: bool = False) -> Path:
        if not raw_path:
            return self._workspace_root
        return resolve_confined_path(
            raw_path,
            self._workspace_root,
            allow_internal=allow_internal,
            require_exists=False,
            reject_hardlinks=True,
            expected_root_identity=self._root_identity,
        )

    def _reject(
        self,
        envelope: OrganInvocationEnvelope,
        *,
        status: OrganResponseStatus,
        error_code: str,
        error_message: str,
        started_ns: int,
    ) -> OrganResponseEnvelope:
        return OrganResponseEnvelope(
            organ_id=self._spec.organ_id,
            capability=envelope.capability,
            status=status,
            correlation_id=envelope.correlation_id,
            idempotency_key=envelope.idempotency_key,
            task_id=envelope.task_id,
            task_revision=envelope.task_revision,
            data={},
            error_code=error_code,
            error_message=error_message,
            duration_ms=(time.monotonic_ns() - started_ns) / 1_000_000.0,
        )

    def invoke(self, envelope: OrganInvocationEnvelope) -> OrganResponseEnvelope:
        started_ns = time.monotonic_ns()
        supported = {c.capability_id for c in self._spec.capabilities}
        if envelope.capability not in supported:
            return self._reject(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="UNSUPPORTED_CAPABILITY",
                error_message=f"Capability '{envelope.capability}' is not supported by '{self._spec.organ_id}'",
                started_ns=started_ns,
            )
        try:
            return self._execute(envelope, started_ns)
        except PathConfinementError as exc:
            return self._reject(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="PATH_CONFINEMENT_VIOLATION",
                error_message=str(exc),
                started_ns=started_ns,
            )
        except Exception as exc:  # noqa: BLE001 — fail-closed organ boundary; returns FAILED envelope
            return self._reject(
                envelope,
                status=OrganResponseStatus.FAILED,
                error_code="ORGAN_EXECUTION_ERROR",
                error_message=f"{type(exc).__name__}: {exc}",
                started_ns=started_ns,
            )

    def _execute(
        self, envelope: OrganInvocationEnvelope, started_ns: int
    ) -> OrganResponseEnvelope:
        raise NotImplementedError


class CartographyOrganAdapter(BaseOrganAdapter):
    """Adapter for Organ 1: ArchitectureCartographer."""

    def __init__(self, workspace_root: Path | str) -> None:
        super().__init__(
            workspace_root,
            OrganRegistrationSpec(
                organ_id="cartography",
                display_name="Architecture Cartographer",
                version="2.1.0",
                capabilities=(
                    OrganCapabilitySpec(
                        capability_id="architecture.scan",
                        description="Scan repository tech stacks, modules, and architecture map.",
                        read_only=True,
                        default_timeout_seconds=20.0,
                    ),
                ),
                dependencies=(),
                authority_scope="ADVISORY",
            ),
        )

    def _execute(
        self, envelope: OrganInvocationEnvelope, started_ns: int
    ) -> OrganResponseEnvelope:
        target_root = self._confine_target(envelope.payload.get("target_path"))
        max_files = int(envelope.payload.get("max_files", 500))
        max_files = max(1, min(max_files, 5000))

        cartographer = ArchitectureCartographer(target_root)
        primary_stack, all_stacks = cartographer.detect_tech_stacks()
        arch_map = cartographer.scan(max_files=max_files)
        raw_map = _to_json_safe(arch_map)
        if not isinstance(raw_map, dict):
            raw_map = {"raw": raw_map}

        data = {
            "primary_stack": _to_json_safe(primary_stack),
            "detected_stacks": _to_json_safe(all_stacks),
            "total_files": raw_map.get("total_files", 0),
            "modules_count": len(raw_map.get("modules", []))
            if isinstance(raw_map.get("modules"), list)
            else 0,
            "entry_points": raw_map.get("entry_points", [])[:20]
            if isinstance(raw_map.get("entry_points"), list)
            else [],
        }
        evidence = (
            OrganEvidenceItem(
                category=EvidenceCategory.OBSERVATION,
                summary=f"Detected primary stack {data['primary_stack']} across {data['total_files']} files.",
                source_organ="cartography",
                confidence=0.95,
                details={"primary_stack": data["primary_stack"], "total_files": data["total_files"]},
            ),
        )
        return OrganResponseEnvelope(
            organ_id=self._spec.organ_id,
            capability=envelope.capability,
            status=OrganResponseStatus.SUCCESS,
            correlation_id=envelope.correlation_id,
            idempotency_key=envelope.idempotency_key,
            task_id=envelope.task_id,
            task_revision=envelope.task_revision,
            data=data,
            evidence=evidence,
            duration_ms=(time.monotonic_ns() - started_ns) / 1_000_000.0,
        )


class ScreenIntelOrganAdapter(BaseOrganAdapter):
    """Adapter for Organ 2: ScreenIntelligenceScanner."""

    def __init__(self, workspace_root: Path | str) -> None:
        super().__init__(
            workspace_root,
            OrganRegistrationSpec(
                organ_id="screen_intel",
                display_name="Screen Intelligence Scanner",
                version="2.1.0",
                capabilities=(
                    OrganCapabilitySpec(
                        capability_id="screen_intel.scan",
                        description="Discover UI screens, routes, and interactive surface models.",
                        read_only=True,
                        default_timeout_seconds=20.0,
                    ),
                ),
                dependencies=("cartography",),
                authority_scope="ADVISORY",
            ),
        )

    def _execute(
        self, envelope: OrganInvocationEnvelope, started_ns: int
    ) -> OrganResponseEnvelope:
        target_root = self._confine_target(envelope.payload.get("target_path"))
        scanner = ScreenIntelligenceScanner(target_root)
        screens = scanner.scan_all_screens()
        screens_safe = _to_json_safe(screens)
        if not isinstance(screens_safe, list):
            screens_safe = []

        data = {
            "screen_count": len(screens_safe),
            "screens": screens_safe[:50],
        }
        evidence = (
            OrganEvidenceItem(
                category=EvidenceCategory.OBSERVATION,
                summary=f"Discovered {len(screens_safe)} UI screen models under confined workspace.",
                source_organ="screen_intel",
                confidence=0.9,
                details={"screen_count": len(screens_safe)},
            ),
        )
        return OrganResponseEnvelope(
            organ_id=self._spec.organ_id,
            capability=envelope.capability,
            status=OrganResponseStatus.SUCCESS,
            correlation_id=envelope.correlation_id,
            idempotency_key=envelope.idempotency_key,
            task_id=envelope.task_id,
            task_revision=envelope.task_revision,
            data=data,
            evidence=evidence,
            duration_ms=(time.monotonic_ns() - started_ns) / 1_000_000.0,
        )


class VisionAnchorOrganAdapter(BaseOrganAdapter):
    """Adapter for Organ 3: VisionAnchorAuditor."""

    def __init__(self, workspace_root: Path | str) -> None:
        super().__init__(
            workspace_root,
            OrganRegistrationSpec(
                organ_id="vision_anchor",
                display_name="Vision Anchor Auditor",
                version="2.1.0",
                capabilities=(
                    OrganCapabilitySpec(
                        capability_id="vision_anchor.audit",
                        description="Audit project alignment against architectural vision invariants.",
                        read_only=True,
                        default_timeout_seconds=20.0,
                    ),
                ),
                dependencies=("cartography",),
                authority_scope="ADVISORY",
            ),
        )

    def _execute(
        self, envelope: OrganInvocationEnvelope, started_ns: int
    ) -> OrganResponseEnvelope:
        target_root = self._confine_target(envelope.payload.get("target_path"))
        max_files = int(envelope.payload.get("max_files", 500))
        max_files = max(1, min(max_files, 5000))

        auditor = VisionAnchorAuditor(target_root)
        report = auditor.audit_project(max_files=max_files)
        report_safe = _to_json_safe(report)
        if not isinstance(report_safe, dict):
            report_safe = {"raw": report_safe}

        drifts = report_safe.get("drifts", [])
        drift_count = len(drifts) if isinstance(drifts, list) else 0
        data = {
            "alignment_score": report_safe.get("alignment_score", 1.0),
            "drift_count": drift_count,
            "drifts": drifts[:25] if isinstance(drifts, list) else [],
            "summary": report_safe.get("summary", ""),
        }
        evidence = (
            OrganEvidenceItem(
                category=EvidenceCategory.ANALYSIS,
                summary=f"Vision Anchor audit completed with {drift_count} drift finding(s).",
                source_organ="vision_anchor",
                confidence=0.92,
                details={"drift_count": drift_count, "alignment_score": data["alignment_score"]},
            ),
        )
        return OrganResponseEnvelope(
            organ_id=self._spec.organ_id,
            capability=envelope.capability,
            status=OrganResponseStatus.SUCCESS,
            correlation_id=envelope.correlation_id,
            idempotency_key=envelope.idempotency_key,
            task_id=envelope.task_id,
            task_revision=envelope.task_revision,
            data=data,
            evidence=evidence,
            duration_ms=(time.monotonic_ns() - started_ns) / 1_000_000.0,
        )


class AutoDeliberationOrganAdapter(BaseOrganAdapter):
    """Adapter for Organ 4: AutoDeliberationOrchestrator."""

    def __init__(self, workspace_root: Path | str) -> None:
        super().__init__(
            workspace_root,
            OrganRegistrationSpec(
                organ_id="auto_deliberation",
                display_name="Auto Deliberation Council",
                version="2.1.0",
                capabilities=(
                    OrganCapabilitySpec(
                        capability_id="deliberation.evaluate_risk",
                        description="Evaluate change risk and generate advisory council recommendations.",
                        read_only=True,
                        default_timeout_seconds=15.0,
                    ),
                ),
                dependencies=("cartography", "vision_anchor"),
                authority_scope="ADVISORY",
            ),
        )
        self._engine = AutoDeliberationOrchestrator()

    def _execute(
        self, envelope: OrganInvocationEnvelope, started_ns: int
    ) -> OrganResponseEnvelope:
        raw_file = envelope.payload.get("file_path") or "README.md"
        confined_file = self._confine_target(str(raw_file))
        rel_path = str(confined_file.relative_to(self._workspace_root))
        diff_text = str(envelope.payload.get("diff_text", ""))
        affected_count = int(envelope.payload.get("affected_file_count", 1))
        affected_count = max(1, affected_count)

        decision = self._engine.evaluate_change_risk(
            file_path=rel_path,
            diff_text=diff_text,
            affected_file_count=affected_count,
        )
        decision_safe = _to_json_safe(decision)
        if not isinstance(decision_safe, dict):
            decision_safe = {"raw": decision_safe}

        risk_level = decision_safe.get("risk_level", "LOW")
        evidence = (
            OrganEvidenceItem(
                category=EvidenceCategory.RECOMMENDATION,
                summary=f"Advisory risk assessment for {rel_path}: {risk_level}.",
                source_organ="auto_deliberation",
                confidence=0.9,
                details={
                    "file_path": rel_path,
                    "risk_level": risk_level,
                    "ratified": bool(decision_safe.get("ratified", False)),
                },
            ),
        )
        return OrganResponseEnvelope(
            organ_id=self._spec.organ_id,
            capability=envelope.capability,
            status=OrganResponseStatus.SUCCESS,
            correlation_id=envelope.correlation_id,
            idempotency_key=envelope.idempotency_key,
            task_id=envelope.task_id,
            task_revision=envelope.task_revision,
            data=decision_safe,
            evidence=evidence,
            duration_ms=(time.monotonic_ns() - started_ns) / 1_000_000.0,
        )


class ReflexiveLearnerOrganAdapter(BaseOrganAdapter):
    """Adapter for Organ 5: ReflexiveLearner (non-authoritative candidate rule synthesis)."""

    def __init__(self, workspace_root: Path | str, storage_dir: Path | str | None = None) -> None:
        super().__init__(
            workspace_root,
            OrganRegistrationSpec(
                organ_id="reflexive_learner",
                display_name="Reflexive Learner",
                version="2.1.0",
                capabilities=(
                    OrganCapabilitySpec(
                        capability_id="reflexive.record_failure",
                        description="Record an execution failure episode inside confined UniGov storage.",
                        read_only=False,
                        requires_authorization=True,
                        default_timeout_seconds=10.0,
                    ),
                    OrganCapabilitySpec(
                        capability_id="reflexive.synthesize_rules",
                        description="Cluster failure episodes and propose PENDING_APPROVAL candidate rules.",
                        read_only=True,
                        default_timeout_seconds=10.0,
                    ),
                ),
                dependencies=(),
                authority_scope="ADVISORY",
            ),
        )
        raw_storage = str(storage_dir) if storage_dir is not None else ".unigov/reflexive_memory"
        self._storage_dir = self._confine_target(raw_storage, allow_internal=True)
        self._learner: ReflexiveLearner | None = None

    def initialize(self) -> None:
        self._storage_dir.mkdir(parents=True, exist_ok=True)
        self._learner = ReflexiveLearner(storage_dir=self._storage_dir)
        super().initialize()

    def _get_learner(self) -> ReflexiveLearner:
        if self._learner is None:
            self._storage_dir.mkdir(parents=True, exist_ok=True)
            self._learner = ReflexiveLearner(storage_dir=self._storage_dir)
        return self._learner

    def _execute(
        self, envelope: OrganInvocationEnvelope, started_ns: int
    ) -> OrganResponseEnvelope:
        learner = self._get_learner()

        if envelope.capability == "reflexive.record_failure":
            raw_category = str(envelope.payload.get("category", "UNKNOWN"))
            try:
                category = ErrorCategory(raw_category)
            except ValueError:
                category = ErrorCategory.UNKNOWN
            raw_file = str(envelope.payload.get("file_path") or "unknown.py")
            confined_file = self._confine_target(raw_file)
            rel_file = str(confined_file.relative_to(self._workspace_root))
            error_msg = str(envelope.payload.get("error_message") or "unspecified failure")

            episode = learner.record_failure(category, rel_file, error_msg)
            episode_safe = _to_json_safe(episode)
            if not isinstance(episode_safe, dict):
                episode_safe = {"episode": episode_safe}

            return OrganResponseEnvelope(
                organ_id=self._spec.organ_id,
                capability=envelope.capability,
                status=OrganResponseStatus.SUCCESS,
                correlation_id=envelope.correlation_id,
                idempotency_key=envelope.idempotency_key,
                task_id=envelope.task_id,
                task_revision=envelope.task_revision,
                data={"episode": episode_safe},
                evidence=(
                    OrganEvidenceItem(
                        category=EvidenceCategory.OBSERVATION,
                        summary=f"Recorded failure episode for {rel_file} ({category.value}).",
                        source_organ="reflexive_learner",
                        confidence=1.0,
                        details={"file_path": rel_file, "category": category.value},
                    ),
                ),
                side_effects=(
                    OrganSideEffect(
                        effect_type="APPEND_REFLEXIVE_EPISODE",
                        target=str(self._storage_dir.relative_to(self._workspace_root)),
                        mutating=True,
                        authorized_by=envelope.actor,
                    ),
                ),
                duration_ms=(time.monotonic_ns() - started_ns) / 1_000_000.0,
            )

        threshold = max(1, int(envelope.payload.get("recurrence_threshold", 2)))
        rules = learner.cluster_and_synthesize_rules(recurrence_threshold=threshold)
        rules_safe: list[dict[str, Any]] = []
        for rule in _to_json_safe(rules):
            if isinstance(rule, dict):
                # Enforce human-approval invariant: organs may never emit auto-approved rules.
                rule["status"] = "PENDING_APPROVAL"
                rules_safe.append(rule)

        return OrganResponseEnvelope(
            organ_id=self._spec.organ_id,
            capability=envelope.capability,
            status=OrganResponseStatus.SUCCESS,
            correlation_id=envelope.correlation_id,
            idempotency_key=envelope.idempotency_key,
            task_id=envelope.task_id,
            task_revision=envelope.task_revision,
            data={"candidate_count": len(rules_safe), "candidates": rules_safe},
            evidence=(
                OrganEvidenceItem(
                    category=EvidenceCategory.RECOMMENDATION,
                    summary=f"Synthesized {len(rules_safe)} PENDING_APPROVAL candidate rule(s).",
                    source_organ="reflexive_learner",
                    confidence=0.85,
                    details={"candidate_count": len(rules_safe)},
                ),
            ),
            duration_ms=(time.monotonic_ns() - started_ns) / 1_000_000.0,
        )


def create_default_organ_registry(workspace_root: Path | str) -> OrganRegistry:
    """Create and populate an OrganRegistry with all 5 canonical UniGov organs."""
    registry = OrganRegistry()
    adapters = [
        CartographyOrganAdapter(workspace_root),
        ScreenIntelOrganAdapter(workspace_root),
        VisionAnchorOrganAdapter(workspace_root),
        AutoDeliberationOrganAdapter(workspace_root),
        ReflexiveLearnerOrganAdapter(workspace_root),
    ]
    for adapter in adapters:
        registry.register_organ(adapter, actor="unigov-system", authorized=True)
    return registry
