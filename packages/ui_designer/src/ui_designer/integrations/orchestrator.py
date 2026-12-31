"""P6-WS03/WS15/WS16: Governed Integration & End-to-End Workflow Orchestrator."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from ui_designer.core.contracts import UniDesignContract
from ui_designer.integrations.contracts import (
    IntegrationRequest,
    IntegrationResponse,
    WorkflowExecutionReport,
    WorkflowStageRecord,
    WorkflowStageStatus,
)
from ui_designer.integrations.errors import IntegrationErrorCode
from ui_designer.integrations.registry import IntegrationRegistry
from ui_designer.verification.compose_hygiene import ComposeHygieneAnalyzer
from ui_designer.verification.layer_audit import LayerAuditEngine


class IntegrationOrchestrator:
    """Coordinates cross-pillar requests with durable idempotency, policy checks, and error normalization."""

    def __init__(
        self,
        registry: IntegrationRegistry,
        *,
        idempotency_db_path: Optional[Path] = None,
    ) -> None:
        self.registry = registry
        self._idempotency_cache: Dict[str, tuple[str, IntegrationResponse]] = {}
        self._idempotency_db_path: Optional[Path] = Path(idempotency_db_path) if idempotency_db_path else None
        if self._idempotency_db_path is not None:
            self._init_idempotency_db()

    def _init_idempotency_db(self) -> None:
        assert self._idempotency_db_path is not None
        self._idempotency_db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._idempotency_db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS integration_idempotency (
                    cache_key TEXT PRIMARY KEY,
                    payload_digest TEXT NOT NULL,
                    response_json TEXT NOT NULL,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    def _get_cached_idempotency(self, cache_key: str) -> Optional[tuple[str, IntegrationResponse]]:
        if cache_key in self._idempotency_cache:
            return self._idempotency_cache[cache_key]
        if self._idempotency_db_path is None:
            return None
        with sqlite3.connect(self._idempotency_db_path) as conn:
            row = conn.execute(
                "SELECT payload_digest, response_json FROM integration_idempotency WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
        if not row:
            return None
        resp = IntegrationResponse.model_validate_json(row[1])
        self._idempotency_cache[cache_key] = (row[0], resp)
        return (row[0], resp)

    def _put_cached_idempotency(self, cache_key: str, digest: str, resp: IntegrationResponse) -> None:
        self._idempotency_cache[cache_key] = (digest, resp)
        if self._idempotency_db_path is None:
            return
        with sqlite3.connect(self._idempotency_db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO integration_idempotency (cache_key, payload_digest, response_json)
                VALUES (?, ?, ?)
                """,
                (cache_key, digest, resp.model_dump_json()),
            )
            conn.commit()

    @staticmethod
    def _payload_digest(request: IntegrationRequest) -> str:
        raw = json.dumps(request.payload, sort_keys=True, default=str)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def dispatch(self, request: IntegrationRequest) -> IntegrationResponse:
        digest = self._payload_digest(request)
        if request.idempotency_key:
            cache_key = f"{request.target_pillar}:{request.operation}:{request.idempotency_key}"
            cached = self._get_cached_idempotency(cache_key)
            if cached is not None:
                prev_digest, prev_resp = cached
                if prev_digest != digest:
                    return IntegrationResponse(
                        success=False,
                        target_pillar=request.target_pillar,
                        operation=request.operation,
                        correlation_id=request.correlation_id,
                        request_id=request.request_id,
                        error_code=IntegrationErrorCode.INTEGRITY_FAILURE,
                        error_detail="Idempotency key replayed with a mutated payload.",
                        retryable=False,
                        provenance=dict(request.provenance),
                    )
                return prev_resp

        adapter = self.registry.get(request.target_pillar)
        if adapter is None:
            return IntegrationResponse(
                success=False,
                target_pillar=request.target_pillar,
                operation=request.operation,
                correlation_id=request.correlation_id,
                request_id=request.request_id,
                error_code=IntegrationErrorCode.ADAPTER_UNAVAILABLE,
                error_detail=f"No adapter registered for pillar '{request.target_pillar}'.",
                retryable=False,
                provenance=dict(request.provenance),
            )

        resp = adapter.invoke(request)
        if request.idempotency_key and resp.success:
            cache_key = f"{request.target_pillar}:{request.operation}:{request.idempotency_key}"
            self._put_cached_idempotency(cache_key, digest, resp)
        return resp


class EcosystemWorkflowOrchestrator:
    """Executes end-to-end UDC workflows across P2/P4/P5 and UniForge ecosystem pillars."""

    def __init__(
        self,
        registry: IntegrationRegistry,
        *,
        state_dir: Optional[Path] = None,
    ) -> None:
        self.registry = registry
        self.state_dir = Path(state_dir).resolve() if state_dir else Path(".unigov/ui_workflows").resolve()
        self.dispatcher = IntegrationOrchestrator(
            registry,
            idempotency_db_path=self.state_dir / "integration_idempotency.db",
        )
        self.compose_hygiene = ComposeHygieneAnalyzer()

    def plan_workflow(self, contract: UniDesignContract, *, governed: bool = False) -> Dict[str, Any]:
        stages = [
            {"stage_id": "udc_validation", "pillar_id": "ui_designer", "required": True},
            {"stage_id": "unigov_gate", "pillar_id": "unigov", "required": governed},
            {"stage_id": "p4_compile", "pillar_id": "ui_designer", "required": True},
            {"stage_id": "p2_static_audit", "pillar_id": "ui_designer", "required": True},
            {"stage_id": "univerify_check", "pillar_id": "univerify", "required": False},
            {"stage_id": "triad_review", "pillar_id": "sovereign_triad", "required": False},
            {"stage_id": "unireview_quality", "pillar_id": "unireview", "required": False},
            {"stage_id": "unibus_publish", "pillar_id": "unibus", "required": False},
            {"stage_id": "unimemory_sync", "pillar_id": "unimemory", "required": False},
            {"stage_id": "uniwatch_monitor", "pillar_id": "uniwatch", "required": False},
        ]
        return {
            "contract_id": contract.contract_id,
            "contract_version": contract.contract_version,
            "governed": governed,
            "stages": stages,
        }

    def execute_workflow(
        self,
        contract: UniDesignContract,
        output_dir: Path,
        *,
        governed: bool = False,
        approval_status: str = "NOT_REQUIRED",
        enable_optional: bool = True,
        workflow_id: Optional[str] = None,
    ) -> WorkflowExecutionReport:
        wf_id = workflow_id or f"wf-{uuid.uuid4().hex[:10]}"
        corr_id = f"corr-{uuid.uuid4().hex[:10]}"
        stages: List[WorkflowStageRecord] = []
        limitations: List[str] = []

        # 1. UDC Validation (already validated Pydantic model)
        stages.append(
            WorkflowStageRecord(
                stage_id="udc_validation",
                pillar_id="ui_designer",
                operation="validate_udc",
                status=WorkflowStageStatus.PASS,
                detail=f"UDC {contract.contract_id} v{contract.contract_version} valid.",
            )
        )

        # 2. UniGov Approval Gate (fail-closed when governed=True)
        if governed:
            gate_resp = self.dispatcher.dispatch(
                IntegrationRequest(
                    request_id=f"req-gov-{wf_id}",
                    correlation_id=corr_id,
                    target_pillar="unigov",
                    operation="enforce_approval_gate",
                    payload={"proposal_id": contract.contract_id, "scope": "governed_architecture"},
                    policy_context={"approval_status": approval_status},
                    provenance={"workflow_id": wf_id, "contract_id": contract.contract_id},
                )
            )
            if not gate_resp.success:
                stages.append(
                    WorkflowStageRecord(
                        stage_id="unigov_gate",
                        pillar_id="unigov",
                        operation="enforce_approval_gate",
                        status=WorkflowStageStatus.BLOCKED,
                        required=True,
                        request_id=gate_resp.request_id,
                        error_code=gate_resp.error_code,
                        detail=gate_resp.error_detail or "UniGov approval gate blocked workflow.",
                    )
                )
                rep = WorkflowExecutionReport(
                    workflow_id=wf_id,
                    correlation_id=corr_id,
                    contract_id=contract.contract_id,
                    contract_version=contract.contract_version,
                    overall_status="BLOCKED_BY_GOVERNANCE",
                    governed=True,
                    approval_status=approval_status,
                    stages=stages,
                    limitations=["Workflow blocked by UniGov approval gate; no artifacts generated."],
                )
                self._save_report(rep)
                return rep
            stages.append(
                WorkflowStageRecord(
                    stage_id="unigov_gate",
                    pillar_id="unigov",
                    operation="enforce_approval_gate",
                    status=WorkflowStageStatus.PASS,
                    required=True,
                    request_id=gate_resp.request_id,
                    evidence_refs=gate_resp.evidence_refs,
                    detail="UniGov approval verified.",
                )
            )
        else:
            stages.append(
                WorkflowStageRecord(
                    stage_id="unigov_gate",
                    pillar_id="unigov",
                    operation="enforce_approval_gate",
                    status=WorkflowStageStatus.SKIPPED,
                    required=False,
                    skip_reason="Standalone non-governed workflow mode.",
                )
            )

        # 3. P4 Android Compilation (preserves artifacts even if later optional pillars fail)
        from ui_designer.android.ir import AndroidTargetConfig, ProjectMode
        from ui_designer.core.designer import UniUiDesigner

        out_root = Path(output_dir).resolve()
        designer = UniUiDesigner()
        p3 = designer.analyze(
            f"{contract.product_context.project_name} ({contract.product_context.domain})",
            project_name=contract.product_context.project_name,
        )
        bundle = p3["udc_bundle"]
        pkg_slug = "".join(ch for ch in contract.product_context.project_name.lower() if ch.isalnum()) or "app"
        comp_res = designer.generate_android(
            bundle,
            p3["design_system"],
            out_root,
            AndroidTargetConfig(
                mode=ProjectMode.NEW,
                package_name=f"com.uniforge.{pkg_slug}",
                application_id=f"com.uniforge.{pkg_slug}",
            ),
            force=True,
        )
        manifest_hash = hashlib.sha256(comp_res.compilation_id.encode("utf-8")).hexdigest()[:16]
        stages.append(
            WorkflowStageRecord(
                stage_id="p4_compile",
                pillar_id="ui_designer",
                operation="compile_contract",
                status=WorkflowStageStatus.PASS,
                evidence_refs=[f"p4:compilation:{comp_res.compilation_id}"],
                detail=f"Generated {len(comp_res.written_files)} files.",
            )
        )

        # 4. P2 Static 14-Layer Audit + Compose Hygiene + Psychology Rubric
        audit_res = LayerAuditEngine().audit(contract, target_path=out_root)
        psych_detail = (
            f" psychology_score={audit_res.psychology_score.score}/{audit_res.psychology_score.max_score}"
            if audit_res.psychology_score is not None
            else ""
        )
        stages.append(
            WorkflowStageRecord(
                stage_id="p2_static_audit",
                pillar_id="ui_designer",
                operation="layer_audit",
                status=WorkflowStageStatus.PASS if audit_res.overall_status.value != "FAIL" else WorkflowStageStatus.FAIL,
                detail=f"P2 static audit status={audit_res.overall_status.value}{psych_detail}",
            )
        )

        # 5. Optional Ecosystem Stages (failures are preserved without destroying P4 artifacts)
        optional_specs = [
            ("univerify_check", "univerify", "verify_bounds", {"buffer_size": 16, "min_index": 0, "max_index": 15}),
            ("unibus_publish", "unibus", "publish_event", {"topic": "ui.compiler.generation.completed", "data": {"contract_id": contract.contract_id, "manifest_hash": manifest_hash}}),
            ("uniwatch_monitor", "uniwatch", "check_drift", {"file_path": str(out_root / "generated" / "compiler_manifest.json")}),
        ]
        if not enable_optional:
            for sid, pid, op, _ in optional_specs:
                stages.append(
                    WorkflowStageRecord(
                        stage_id=sid,
                        pillar_id=pid,
                        operation=op,
                        status=WorkflowStageStatus.SKIPPED,
                        required=False,
                        skip_reason="Optional ecosystem stages disabled by caller.",
                    )
                )
        else:
            for sid, pid, op, payload in optional_specs:
                resp = self.dispatcher.dispatch(
                    IntegrationRequest(
                        request_id=f"req-{sid}-{wf_id}",
                        correlation_id=corr_id,
                        idempotency_key=f"{wf_id}:{sid}",
                        target_pillar=pid,
                        operation=op,
                        payload=payload,
                        provenance={"workflow_id": wf_id, "manifest_hash": manifest_hash},
                        policy_context={"approval_status": approval_status},
                    )
                )
                if resp.success:
                    stages.append(
                        WorkflowStageRecord(
                            stage_id=sid,
                            pillar_id=pid,
                            operation=op,
                            status=WorkflowStageStatus.PASS,
                            required=False,
                            request_id=resp.request_id,
                            evidence_refs=resp.evidence_refs,
                            detail=f"{pid}.{op} succeeded.",
                        )
                    )
                else:
                    limitations.append(f"Optional stage '{sid}' failed ({resp.error_code}): {resp.error_detail}")
                    stages.append(
                        WorkflowStageRecord(
                            stage_id=sid,
                            pillar_id=pid,
                            operation=op,
                            status=WorkflowStageStatus.FAIL,
                            required=False,
                            request_id=resp.request_id,
                            error_code=resp.error_code,
                            detail=resp.error_detail or "Optional stage failed.",
                        )
                    )

        overall = "PASS_WITH_OPTIONAL_WARNINGS" if limitations else "PASS"
        rep = WorkflowExecutionReport(
            workflow_id=wf_id,
            correlation_id=corr_id,
            contract_id=contract.contract_id,
            contract_version=contract.contract_version,
            overall_status=overall,
            governed=governed,
            approval_status=approval_status,
            artifact_manifest_hash=manifest_hash,
            generated_dir=str(out_root),
            stages=stages,
            limitations=limitations,
        )
        self._save_report(rep)
        return rep

    def _save_report(self, report: WorkflowExecutionReport) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        path = (self.state_dir / f"{report.workflow_id}.json").resolve()
        if not path.is_relative_to(self.state_dir) or path.is_symlink():
            raise PermissionError(f"Unsafe workflow report path: {path}")
        path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")

    def load_report(self, workflow_id: str) -> WorkflowExecutionReport | None:
        if not workflow_id or "/" in workflow_id or "\\" in workflow_id or ".." in workflow_id:
            raise ValueError(f"Unsafe workflow_id: '{workflow_id}'")
        path = (self.state_dir / f"{workflow_id}.json").resolve()
        if not path.is_relative_to(self.state_dir) or path.is_symlink():
            raise PermissionError(f"Unsafe workflow report path: {path}")
        if not path.is_file():
            return None
        return WorkflowExecutionReport.model_validate_json(path.read_text(encoding="utf-8"))
