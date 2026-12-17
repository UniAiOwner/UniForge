"""UF-MA-07: Unified Governed Invocation Contract (CLI, JSON, MCP).

Converges CLI, structured JSON, and MCP tool invocations onto a single governed
execution lifecycle:
    Receive -> Parse -> Validate -> Authenticate -> Resolve Capability
    -> Evaluate Policy -> Authorize -> Execute -> Verify -> Record -> Return

Authority Boundaries:
    - No adapter may bypass UniGov human approval or policy evaluation.
    - Caller-supplied identity strings or boolean flags NEVER establish human auth.
    - ProgressiveContextContract (MA-05) informs execution, never grants permission.
    - AgentTurnLedger (MA-06) records non-authoritative observability traces only.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field

from unigov.governance_approvals import evaluate_governance_approval, verify_governance_decision_in_db
from unigov.progressive_context import (
    ProgressiveContextContract,
    assemble_progressive_context,
)
from unigov.turn_ledger import AgentTurnLedger, TurnStatus, redact_secrets

INVOCATION_CONTRACT_VERSION = "1.0"
MAX_JSON_INPUT_BYTES = 131072


class InvocationOrigin(str, Enum):
    CLI = "CLI"
    JSON = "JSON"
    MCP = "MCP"


class PrincipalType(str, Enum):
    HUMAN_AUTHENTICATED = "HUMAN_AUTHENTICATED"
    SERVICE_AUTHENTICATED = "SERVICE_AUTHENTICATED"
    AGENT = "AGENT"
    UNAUTHENTICATED = "UNAUTHENTICATED"


class InvocationStatus(str, Enum):
    RECEIVED = "RECEIVED"
    VALIDATED = "VALIDATED"
    AUTHORIZATION_PENDING = "AUTHORIZATION_PENDING"
    DENIED = "DENIED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"


class InvocationIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = "anonymous"
    claimed_principal_type: PrincipalType = PrincipalType.UNAUTHENTICATED


class InvocationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = INVOCATION_CONTRACT_VERSION
    invocation_id: str = Field(default_factory=lambda: f"inv-{uuid.uuid4().hex[:14]}")
    task_id: Optional[str] = None
    turn_id: Optional[str] = None
    origin: InvocationOrigin
    identity: InvocationIdentity = Field(default_factory=InvocationIdentity)
    capability_id: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    context_query: Optional[str] = None
    idempotency_key: Optional[str] = None
    timeout_seconds: float = 30.0
    cancelled: bool = False
    approval_request_id: Optional[str] = None
    evidence_ids: List[str] = Field(default_factory=list)


class InvocationError(BaseModel):
    code: str
    message: str
    retryable: bool = False
    details: Dict[str, Any] = Field(default_factory=dict)


class InvocationResult(BaseModel):
    contract_version: str = INVOCATION_CONTRACT_VERSION
    invocation_id: str
    turn_id: Optional[str] = None
    origin: InvocationOrigin
    capability_id: str
    status: InvocationStatus
    exit_code: int
    output: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[InvocationError] = None
    governance_outcome: Dict[str, Any] = Field(default_factory=dict)
    verification_outcome: Dict[str, Any] = Field(default_factory=dict)
    context_diagnostics: Dict[str, Any] = Field(default_factory=dict)
    result_digest: str = ""
    redacted: bool = True
    idempotent_replay: bool = False
    execution_mode_used: str = "NONE"
    sandbox_evidence: Dict[str, Any] = Field(default_factory=dict)
    correlation_id: str = ""
    bus_events: List[Dict[str, Any]] = Field(default_factory=list)
    watch_observations: List[Dict[str, Any]] = Field(default_factory=list)
    watch_anomalies: List[str] = Field(default_factory=list)


class CapabilitySpec(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    capability_id: str
    version: str = "1.0"
    description: str = ""
    risk_level: str = "LOW"  # LOW | MEDIUM | HIGH | CRITICAL
    requires_human_approval: bool = False
    allow_unauthenticated: bool = False
    required_params: List[str] = Field(default_factory=list)
    timeout_seconds: float = 30.0
    supports_cancellation: bool = True
    execution_mode: str = "HOST"  # HOST | SANDBOX_REQUIRED | SANDBOX_GRADLE
    handler: Optional[Callable[[InvocationRequest, Dict[str, Any]], Dict[str, Any]]] = None
    sandbox_source_builder: Optional[Callable[[InvocationRequest], str]] = None
    gradle_args_builder: Optional[Callable[[InvocationRequest], List[str]]] = None


class CapabilityRegistry:
    """Explicit capability-discovery and dispatch registry (never auto-grants privilege)."""

    def __init__(self) -> None:
        self._caps: Dict[str, CapabilitySpec] = {}

    def register(self, spec: CapabilitySpec) -> None:
        self._caps[spec.capability_id] = spec

    def get(self, capability_id: str) -> Optional[CapabilitySpec]:
        return self._caps.get(capability_id)

    def list_capabilities(self) -> List[Dict[str, Any]]:
        return [
            {
                "capability_id": c.capability_id,
                "version": c.version,
                "risk_level": c.risk_level,
                "requires_human_approval": c.requires_human_approval,
                "required_params": list(c.required_params),
            }
            for c in sorted(self._caps.values(), key=lambda x: x.capability_id)
        ]


_PATH_KEYS = {"file_path", "path", "target_path", "workspace_path", "destination", "src_path", "dst_path"}


def _check_path_params(obj: Any, workspace_root: Path) -> Optional[str]:
    if isinstance(obj, dict):
        for key, val in obj.items():
            if key in _PATH_KEYS and val is not None:
                raw = str(val)
                p = Path(raw)
                if ".." in p.parts:
                    return f"Path traversal rejected in '{key}': {raw}"
                resolved = (workspace_root / p).resolve() if not p.is_absolute() else p.resolve()
                try:
                    resolved.relative_to(workspace_root.resolve())
                except ValueError:
                    return f"Path '{raw}' escapes workspace_root."
            nested_err = _check_path_params(val, workspace_root)
            if nested_err is not None:
                return nested_err
    elif isinstance(obj, list):
        for item in obj:
            nested_err = _check_path_params(item, workspace_root)
            if nested_err is not None:
                return nested_err
    return None


def _digest_dict(data: Dict[str, Any]) -> str:
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class UnifiedInvocationDispatcher:
    """Single canonical governed execution lifecycle shared by CLI, JSON, and MCP."""

    def __init__(
        self,
        *,
        project_root: Path,
        registry: CapabilityRegistry,
        state_db_path: Optional[Path] = None,
        turn_ledger_db_path: Optional[Path] = None,
        sandbox_enabled: bool = True,
        sandbox_backend_factory: Optional[Callable[[Path, float], Any]] = None,
        unibus_enabled: bool = True,
        uniwatch_enabled: bool = True,
    ) -> None:
        from unigov.operational_lifecycle import UniBusCoordinator, UniWatchLifecycleMonitor

        self.project_root = Path(project_root).resolve()
        self.registry = registry
        self.state_db_path = Path(state_db_path) if state_db_path else (self.project_root / ".unigov" / "state.db")
        self.turn_ledger_db_path = (
            Path(turn_ledger_db_path)
            if turn_ledger_db_path
            else (self.project_root / ".unigov" / "turn_ledger.db")
        )
        self.sandbox_enabled = sandbox_enabled
        self.sandbox_backend_factory = sandbox_backend_factory
        self.unibus_enabled = unibus_enabled
        self.uniwatch_enabled = uniwatch_enabled
        self.bus_coordinator = UniBusCoordinator(self.project_root) if unibus_enabled else None
        self.watch_monitor = UniWatchLifecycleMonitor(self.project_root) if uniwatch_enabled else None
        self._idempotency_cache: Dict[str, Tuple[str, InvocationResult]] = {}

    def _observe_and_publish(
        self,
        req: InvocationRequest,
        *,
        corr_id: str,
        stage: str,
        severity: str,
        topic: str,
        message: str,
        bus_events: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        task_id = req.task_id or req.invocation_id
        if self.watch_monitor is not None:
            self.watch_monitor.observe(
                correlation_id=corr_id,
                task_id=task_id,
                execution_id=req.invocation_id,
                stage=stage,
                severity=severity,
                message=message,
                metadata=metadata,
            )
        if self.bus_coordinator is not None:
            evt = self.bus_coordinator.publish_lifecycle_event(
                topic=topic,
                correlation_id=corr_id,
                task_id=task_id,
                invocation_id=req.invocation_id,
                payload={"stage": stage, "severity": severity, **(metadata or {})},
            )
            if bus_events is not None:
                bus_events.append(evt)

    def _record_turn_completion(
        self,
        req: InvocationRequest,
        *,
        turn_id: str,
        status: InvocationStatus,
        gov_outcome: Optional[Dict[str, Any]],
    ) -> None:
        ledger = AgentTurnLedger(self.turn_ledger_db_path, workspace_root=self.project_root)
        ledger.record_governance_ref(
            turn_id=turn_id,
            approval_request_id=req.approval_request_id or (gov_outcome or {}).get("approval_request_id"),
            credential_id=(gov_outcome or {}).get("credential_id"),
            verification_outcome=str((gov_outcome or {}).get("human_approval_status", status.value)),
        )
        target_turn_status = (
            TurnStatus.COMPLETED
            if status == InvocationStatus.COMPLETED
            else (
                TurnStatus.AUTHORIZATION_PENDING
                if status == InvocationStatus.AUTHORIZATION_PENDING
                else TurnStatus.FAILED
            )
        )
        ledger.transition_turn(turn_id=turn_id, target_status=target_turn_status, reason=status.value)

    def _finalize(
        self,
        req: InvocationRequest,
        *,
        turn_id: Optional[str],
        status: InvocationStatus,
        exit_code: int,
        output: Optional[Dict[str, Any]] = None,
        error: Optional[InvocationError] = None,
        gov_outcome: Optional[Dict[str, Any]] = None,
        ver_outcome: Optional[Dict[str, Any]] = None,
        ctx_diag: Optional[Dict[str, Any]] = None,
        execution_mode_used: str = "NONE",
        sandbox_evidence: Optional[Dict[str, Any]] = None,
        corr_id: Optional[str] = None,
        bus_events: Optional[List[Dict[str, Any]]] = None,
        lease_acquired: bool = False,
    ) -> InvocationResult:
        correlation_id = corr_id or f"corr-{req.invocation_id}"
        events_log = list(bus_events or [])

        if status != InvocationStatus.COMPLETED:
            sev = (
                "TIMEOUT"
                if status == InvocationStatus.TIMED_OUT
                else ("WARNING" if status in (InvocationStatus.AUTHORIZATION_PENDING, InvocationStatus.CANCELLED) else "FAILURE")
            )
            self._observe_and_publish(
                req,
                corr_id=correlation_id,
                stage=status.value,
                severity=sev,
                topic=f"invocation.{status.value.lower()}",
                message=error.message if error else status.value,
                bus_events=events_log,
            )

        if lease_acquired and self.bus_coordinator is not None and req.task_id:
            self.bus_coordinator.release_task_lease(task_id=req.task_id, owner_agent=req.identity.actor_id)

        if turn_id is not None:
            self._record_turn_completion(req, turn_id=turn_id, status=status, gov_outcome=gov_outcome)

        watch_obs = self.watch_monitor.export_observations(correlation_id=correlation_id) if self.watch_monitor is not None else []
        watch_anomalies = self.watch_monitor.detect_anomalies(correlation_id=correlation_id) if self.watch_monitor is not None else []
        safe_out = redact_secrets(output or {})
        return InvocationResult(
            contract_version=INVOCATION_CONTRACT_VERSION,
            invocation_id=req.invocation_id,
            turn_id=turn_id,
            origin=req.origin,
            capability_id=req.capability_id,
            status=status,
            exit_code=exit_code,
            output=safe_out,
            error=error,
            governance_outcome=redact_secrets(gov_outcome or {}),
            verification_outcome=redact_secrets(ver_outcome or {}),
            context_diagnostics=redact_secrets(ctx_diag or {}),
            result_digest=_digest_dict({"status": status.value, "output": safe_out}),
            redacted=True,
            execution_mode_used=execution_mode_used,
            sandbox_evidence=redact_secrets(sandbox_evidence or {}),
            correlation_id=correlation_id,
            bus_events=events_log,
            watch_observations=watch_obs,
            watch_anomalies=watch_anomalies,
        )

    def dispatch(self, req: InvocationRequest) -> InvocationResult:
        # 1. Version & Cancellation Check
        if req.contract_version != INVOCATION_CONTRACT_VERSION:
            return self._finalize(
                req,
                turn_id=None,
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(
                    code="UNSUPPORTED_CONTRACT_VERSION",
                    message=f"Unsupported contract_version '{req.contract_version}'.",
                ),
            )

        # 2. Idempotency Check
        req_sig = _digest_dict({"cap": req.capability_id, "params": redact_secrets(req.parameters)})
        if req.idempotency_key:
            cached = self._idempotency_cache.get(req.idempotency_key)
            if cached is not None:
                prev_sig, prev_res = cached
                if prev_sig != req_sig:
                    return self._finalize(
                        req,
                        turn_id=None,
                        status=InvocationStatus.DENIED,
                        exit_code=1,
                        error=InvocationError(
                            code="IDEMPOTENCY_CONFLICT",
                            message="Idempotency key reused with different capability or parameters.",
                        ),
                    )
                return prev_res.model_copy(update={"idempotent_replay": True})

        # 3. Start MA-06 Turn Ledger Entry (non-authoritative observability)
        ledger = AgentTurnLedger(self.turn_ledger_db_path, workspace_root=self.project_root)
        turn = ledger.start_turn(
            task_id=req.task_id or req.invocation_id,
            execution_id=req.invocation_id,
            agent_id=req.identity.actor_id,
            summary={"origin": req.origin.value, "capability_id": req.capability_id},
        )
        turn_id = turn["turn_id"]

        if req.cancelled:
            return self._finalize(
                req,
                turn_id=turn_id,
                status=InvocationStatus.CANCELLED,
                exit_code=130,
                error=InvocationError(code="INVOCATION_CANCELLED", message="Invocation cancelled before execution."),
            )

        # 4. Path Confinement Check
        path_err = _check_path_params(req.parameters, self.project_root)
        if path_err is not None:
            return self._finalize(
                req,
                turn_id=turn_id,
                status=InvocationStatus.DENIED,
                exit_code=1,
                error=InvocationError(code="SECURITY_REJECTED", message=path_err),
            )

        # 5. Capability Resolution & Schema Validation
        cap = self.registry.get(req.capability_id)
        if cap is None:
            return self._finalize(
                req,
                turn_id=turn_id,
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(
                    code="UNKNOWN_CAPABILITY",
                    message=f"Unknown capability '{req.capability_id}'.",
                ),
            )
        missing_params = [p for p in cap.required_params if p not in req.parameters]
        if missing_params:
            return self._finalize(
                req,
                turn_id=turn_id,
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(
                    code="INVALID_PARAMETERS",
                    message=f"Missing required parameters: {missing_params}",
                ),
            )

        # 6. Authentication Gate (never trust caller-supplied HUMAN_AUTHENTICATED string)
        if (
            not cap.allow_unauthenticated
            and req.identity.claimed_principal_type == PrincipalType.UNAUTHENTICATED
            and not req.identity.actor_id.strip()
        ):
            return self._finalize(
                req,
                turn_id=turn_id,
                status=InvocationStatus.DENIED,
                exit_code=1,
                error=InvocationError(code="UNAUTHENTICATED_CALLER", message="Authentication required."),
            )
        if not cap.allow_unauthenticated and req.identity.claimed_principal_type == PrincipalType.UNAUTHENTICATED:
            return self._finalize(
                req,
                turn_id=turn_id,
                status=InvocationStatus.DENIED,
                exit_code=1,
                error=InvocationError(
                    code="UNAUTHENTICATED_CALLER",
                    message="Unauthenticated caller rejected for protected capability.",
                ),
            )

        # 7. UniGov Policy & Human Authorization Gate
        op_id = f"capability.invoke:{cap.capability_id}"
        scope = {
            "capability_id": cap.capability_id,
            "parameters": redact_secrets(req.parameters),
        }
        gov_res = evaluate_governance_approval(
            self.state_db_path,
            operation_id=op_id,
            operation_type="CAPABILITY_INVOCATION",
            scope=scope,
            evidence_ids=req.evidence_ids or [req.invocation_id],
            require_human_approval=cap.requires_human_approval,
        )
        if not gov_res.get("approved"):
            pending = gov_res.get("human_approval_status") == "PENDING_APPROVAL"
            return self._finalize(
                req,
                turn_id=turn_id,
                status=InvocationStatus.AUTHORIZATION_PENDING if pending else InvocationStatus.DENIED,
                exit_code=2 if pending else 1,
                gov_outcome=gov_res,
                error=InvocationError(
                    code="AUTHORIZATION_PENDING" if pending else "AUTHORIZATION_DENIED",
                    message=str(gov_res.get("reason", "Authorization failed.")),
                ),
            )

        if cap.requires_human_approval:
            ok, reason, _ = verify_governance_decision_in_db(
                self.state_db_path,
                decision_id=str(gov_res["decision_id"]),
                operation_id=op_id,
                expected_scope=scope,
                require_human_approval=True,
            )
            if not ok:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.DENIED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    error=InvocationError(code="GOVERNANCE_VERIFICATION_FAILED", message=reason),
                )

        # 8. MA-05 Progressive Context (auto-fed from UniSkill + UniMemory, strictly non-authoritative)
        ctx_diag: Dict[str, Any] = {}
        if req.context_query:
            contract = ProgressiveContextContract(
                task_id=req.task_id or req.invocation_id,
                task_description=req.context_query,
                project_scope=self.project_root.name,
                stable_prefix=f"Capability: {cap.capability_id}",
            )
            skill_db: Optional[Path] = None
            try:
                from uniskill.registry import DEFAULT_DB_PATH

                ws_skill_db = self.project_root / ".uniskill" / "skills.db"
                if ws_skill_db.exists():
                    skill_db = ws_skill_db
                elif DEFAULT_DB_PATH.exists():
                    skill_db = DEFAULT_DB_PATH
            except ImportError:
                skill_db = None

            retriever: Any = None
            mem_eng: Any = None
            try:
                from unimemory.engine import UniMemoryEngine

                mem_eng = UniMemoryEngine()
                retriever = mem_eng.retriever
            except Exception:
                retriever = None

            try:
                pkg = assemble_progressive_context(
                    contract,
                    skill_db_path=skill_db,
                    retriever=retriever,
                    workspace_root=self.project_root,
                )
                ctx_diag = dict(pkg.diagnostics)
                ctx_diag["selected_ids"] = [item.item_id for item in pkg.selected_items]
                ctx_diag["excluded_reasons"] = [
                    {"item_id": ex.item_id, "reason": ex.reason.value}
                    for ex in pkg.excluded_items
                ]
            finally:
                if mem_eng is not None:
                    mem_eng.close()

        # 9. Bounded Execution (UniExec Sandbox vs Host)
        corr_id = f"corr-{req.invocation_id}"
        bus_events: List[Dict[str, Any]] = []
        lease_acquired = False
        if self.bus_coordinator is not None and req.task_id:
            lease_ok, lease_info = self.bus_coordinator.acquire_task_lease(
                task_id=req.task_id,
                owner_agent=req.identity.actor_id,
            )
            if not lease_ok:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.DENIED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    corr_id=corr_id,
                    bus_events=bus_events,
                    error=InvocationError(
                        code="DUPLICATE_TASK_IN_FLIGHT",
                        message=f"Task '{req.task_id}' already holds an active UniBus lease ({lease_info}).",
                    ),
                )
            lease_acquired = True

        self._observe_and_publish(
            req,
            corr_id=corr_id,
            stage="EXECUTION_STARTED",
            severity="INFO",
            topic="invocation.execution_started",
            message=f"Executing capability {cap.capability_id} ({cap.execution_mode})",
            bus_events=bus_events,
        )

        eff_timeout = min(req.timeout_seconds, cap.timeout_seconds)
        exec_mode_used = "NONE"
        sbx_evidence: Dict[str, Any] = {}

        if cap.execution_mode == "SANDBOX_REQUIRED":
            if not self.sandbox_enabled:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    error=InvocationError(
                        code="SANDBOX_UNAVAILABLE",
                        message="Sandbox execution is required but disabled; host fallback is prohibited.",
                    ),
                )
            if cap.sandbox_source_builder is None:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    error=InvocationError(
                        code="SANDBOX_SOURCE_MISSING",
                        message="SANDBOX_REQUIRED capability lacks sandbox_source_builder.",
                    ),
                )
            try:
                from uniexec.models import ExecutionRequest as UniExecRequest, ExecutionStatus as UniExecStatus
                from uniexec.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig
                from uniexec.policy import PolicyContext as UniExecPolicyContext
                from uniexec.runtime import build_default_compat_engine, discover_delegated_cgroup_parent

                sbx_timeout = min(eff_timeout, 10.0)
                if self.sandbox_backend_factory is not None:
                    backend = self.sandbox_backend_factory(self.project_root, sbx_timeout)
                else:
                    cg = discover_delegated_cgroup_parent()
                    backend = LinuxBubblewrapBackend(
                        LinuxSandboxConfig(
                            cgroup_parent=cg,
                            python_executable="/usr/bin/python3",
                            allow_unverified_for_testing=False,
                            trust_mode="VERIFIED_LOCAL",
                            workspace_ro_dir=str(self.project_root),
                            max_timeout_seconds=sbx_timeout,
                        )
                    )
                preflight = backend.preflight()
                if not preflight.ready:
                    failed_checks = [f"{c.name}: {c.detail}" for c in preflight.failures]
                    return self._finalize(
                        req,
                        turn_id=turn_id,
                        status=InvocationStatus.FAILED,
                        exit_code=1,
                        gov_outcome=gov_res,
                        ctx_diag=ctx_diag,
                        execution_mode_used="NONE",
                        sandbox_evidence={"preflight_ready": False, "failures": failed_checks},
                        error=InvocationError(
                            code="SANDBOX_PREFLIGHT_FAILED",
                            message="; ".join(failed_checks) or "Sandbox preflight failed; host fallback prohibited.",
                        ),
                        corr_id=corr_id,
                        bus_events=bus_events,
                        lease_acquired=lease_acquired,
                    )
                ws_hash = hashlib.sha256(str(self.project_root).encode("utf-8")).hexdigest()[:12]
                state_dir = Path.home() / ".unicortex" / "uniexec_state" / ws_hash
                compat = build_default_compat_engine(
                    state_dir=state_dir,
                    workspace_root=self.project_root,
                    backend=backend,
                )
                src = cap.sandbox_source_builder(req)
                ux_res = compat.engine.execute(
                    UniExecRequest(
                        source=src,
                        actor_id=req.identity.actor_id,
                        task_id=req.task_id or req.invocation_id,
                        timeout_seconds=sbx_timeout,
                    ),
                    UniExecPolicyContext(
                        actor_id=req.identity.actor_id,
                        task_id=req.task_id or req.invocation_id,
                    ),
                )
            except Exception as exc:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    error=InvocationError(code="SANDBOX_INIT_ERROR", message=str(exc)),
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                )

            exec_mode_used = "SANDBOX_BWRAP"
            sbx_evidence = {
                "backend": type(backend).__name__,
                "decision_id": ux_res.decision_id,
                "duration_ms": ux_res.duration_ms,
                "status": ux_res.status.value,
                "workspace_ro_dir": str(self.project_root),
            }
            if ux_res.status == UniExecStatus.TIMEOUT:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.TIMED_OUT,
                    exit_code=124,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    error=InvocationError(
                        code="EXECUTION_TIMEOUT",
                        message=ux_res.error_message or f"Sandbox execution timed out after {eff_timeout}s.",
                        retryable=True,
                    ),
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                )
            if ux_res.status == UniExecStatus.BLOCKED:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.DENIED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    error=InvocationError(
                        code=ux_res.error_code or "SANDBOX_BLOCKED",
                        message=ux_res.error_message or "Execution blocked by UniExec policy.",
                    ),
                )
            if ux_res.status != UniExecStatus.SUCCESS:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    error=InvocationError(
                        code=ux_res.error_code or "SANDBOX_EXECUTION_ERROR",
                        message=ux_res.error_message or ux_res.stderr or "Sandbox execution failed.",
                    ),
                )
            parsed_out: Dict[str, Any] = {"stdout": ux_res.stdout, "stderr": ux_res.stderr}
            try:
                maybe_json = json.loads(ux_res.stdout.strip())
                if isinstance(maybe_json, dict):
                    parsed_out = maybe_json
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                parsed_out["stdout_parse_error"] = str(exc)
            handler_out = parsed_out
        elif cap.execution_mode == "SANDBOX_GRADLE":
            if not self.sandbox_enabled:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(
                        code="SANDBOX_UNAVAILABLE",
                        message="Gradle sandbox execution is required but disabled; host fallback prohibited.",
                    ),
                )
            if cap.gradle_args_builder is None:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(code="GRADLE_ARGS_MISSING", message="SANDBOX_GRADLE capability lacks gradle_args_builder."),
                )
            from uniexec.platforms.jvm_gradle import JvmGradleBubblewrapRunner

            gradle_runner = JvmGradleBubblewrapRunner(project_root=self.project_root, timeout_seconds=eff_timeout)
            ok_pf, pf_failures = gradle_runner.preflight()
            if not ok_pf:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used="NONE",
                    sandbox_evidence={"preflight_ready": False, "failures": pf_failures},
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(code="SANDBOX_PREFLIGHT_FAILED", message="; ".join(pf_failures)),
                )
            g_args = cap.gradle_args_builder(req)
            g_res = gradle_runner.run_gradle(g_args, timeout_seconds=eff_timeout)
            exec_mode_used = "SANDBOX_GRADLE_BWRAP"
            sbx_evidence = {
                "backend": g_res.backend_name,
                "duration_ms": g_res.duration_ms,
                "exit_code": g_res.exit_code,
                "gradle_args": g_args,
            }
            if g_res.timed_out:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.TIMED_OUT,
                    exit_code=124,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(code="EXECUTION_TIMEOUT", message=g_res.error_message or "Gradle timed out", retryable=True),
                )
            if not g_res.passed:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=g_res.exit_code,
                    output={"stdout": g_res.stdout[-2000:], "stderr": g_res.stderr[-2000:]},
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    sandbox_evidence=sbx_evidence,
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                    error=InvocationError(code=g_res.error_code or "GRADLE_BUILD_FAILED", message=g_res.error_message or "Gradle failed"),
                )
            handler_out = {"passed": True, "exit_code": g_res.exit_code, "stdout_tail": g_res.stdout[-1000:]}
        else:
            if cap.handler is None:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    error=InvocationError(code="HANDLER_MISSING", message="Capability has no host handler."),
                )
            exec_mode_used = "HOST"
            try:
                with ThreadPoolExecutor(max_workers=1) as pool:
                    fut = pool.submit(cap.handler, req, {"governance": gov_res, "context": ctx_diag})
                    handler_out = fut.result(timeout=eff_timeout)
            except FuturesTimeoutError:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.TIMED_OUT,
                    exit_code=124,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    error=InvocationError(
                        code="EXECUTION_TIMEOUT",
                        message=f"Capability timed out after {eff_timeout}s.",
                        retryable=True,
                    ),
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                )
            except Exception as exc:
                return self._finalize(
                    req,
                    turn_id=turn_id,
                    status=InvocationStatus.FAILED,
                    exit_code=1,
                    gov_outcome=gov_res,
                    ctx_diag=ctx_diag,
                    execution_mode_used=exec_mode_used,
                    error=InvocationError(code="EXECUTION_ERROR", message=str(exc)),
                    corr_id=corr_id,
                    bus_events=bus_events,
                    lease_acquired=lease_acquired,
                )

        # 10. Verification & UniWatch File Audit (UniVerify + UniWatch)
        ver_outcome: Dict[str, Any] = {"verified": True, "digest": _digest_dict(redact_secrets(handler_out))}
        if self.watch_monitor is not None and "target_path" in req.parameters:
            watch_file_res = self.watch_monitor.inspect_workspace_file(str(req.parameters["target_path"]))
            ver_outcome["uniwatch_file_audit"] = watch_file_res

        ledger.record_tool_call(
            turn_id=turn_id,
            tool_id=cap.capability_id,
            invocation_id=req.invocation_id,
            input_summary=req.parameters,
            output_summary=handler_out,
            status="SUCCESS",
        )
        ledger_ok, ledger_msg = ledger.verify_turn_integrity(turn_id)
        if not ledger_ok:
            return self._finalize(
                req,
                turn_id=turn_id,
                status=InvocationStatus.FAILED,
                exit_code=1,
                gov_outcome=gov_res,
                ver_outcome={"verified": False, "ledger_integrity": ledger_msg},
                ctx_diag=ctx_diag,
                execution_mode_used=exec_mode_used,
                sandbox_evidence=sbx_evidence,
                corr_id=corr_id,
                bus_events=bus_events,
                lease_acquired=lease_acquired,
                error=InvocationError(code="LEDGER_INTEGRITY_FAILED", message=ledger_msg),
            )

        self._observe_and_publish(
            req,
            corr_id=corr_id,
            stage="VERIFIED",
            severity="INFO",
            topic="invocation.verified",
            message="Output digest and AgentTurnLedger integrity verified.",
            bus_events=bus_events,
        )
        self._observe_and_publish(
            req,
            corr_id=corr_id,
            stage="COMPLETED",
            severity="COMPLETED",
            topic="invocation.completed",
            message=f"Capability {cap.capability_id} completed.",
            bus_events=bus_events,
        )

        final_res = self._finalize(
            req,
            turn_id=turn_id,
            status=InvocationStatus.COMPLETED,
            exit_code=0,
            output=handler_out,
            gov_outcome=gov_res,
            ver_outcome=ver_outcome,
            ctx_diag=ctx_diag,
            execution_mode_used=exec_mode_used,
            sandbox_evidence=sbx_evidence,
            corr_id=corr_id,
            bus_events=bus_events,
            lease_acquired=lease_acquired,
        )
        if req.idempotency_key:
            self._idempotency_cache[req.idempotency_key] = (req_sig, final_res)
        return final_res


class CLIInvocationAdapter:
    """Normalizes CLI arguments into InvocationRequest and dispatches through shared lifecycle."""

    def __init__(self, dispatcher: UnifiedInvocationDispatcher) -> None:
        self.dispatcher = dispatcher

    def invoke(
        self,
        *,
        capability_id: str,
        parameters: Optional[Dict[str, Any]] = None,
        actor_id: str = "cli-operator",
        principal_type: PrincipalType = PrincipalType.SERVICE_AUTHENTICATED,
        task_id: Optional[str] = None,
        context_query: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        approval_request_id: Optional[str] = None,
        evidence_ids: Optional[List[str]] = None,
        timeout_seconds: float = 30.0,
    ) -> InvocationResult:
        req = InvocationRequest(
            origin=InvocationOrigin.CLI,
            capability_id=capability_id,
            parameters=parameters or {},
            task_id=task_id,
            context_query=context_query,
            idempotency_key=idempotency_key,
            approval_request_id=approval_request_id,
            evidence_ids=list(evidence_ids or []),
            timeout_seconds=timeout_seconds,
            identity=InvocationIdentity(actor_id=actor_id, claimed_principal_type=principal_type),
        )
        return self.dispatcher.dispatch(req)


class JSONInvocationAdapter:
    """Validates bounded JSON envelopes strictly (extra='forbid') and dispatches."""

    def __init__(self, dispatcher: UnifiedInvocationDispatcher) -> None:
        self.dispatcher = dispatcher

    def invoke_json(self, raw_json: str) -> str:
        if len(raw_json.encode("utf-8")) > MAX_JSON_INPUT_BYTES:
            err = InvocationResult(
                invocation_id="inv-oversized",
                origin=InvocationOrigin.JSON,
                capability_id="unknown",
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(
                    code="PAYLOAD_TOO_LARGE",
                    message=f"JSON payload exceeds {MAX_JSON_INPUT_BYTES} bytes.",
                ),
            )
            return err.model_dump_json()
        try:
            data = json.loads(raw_json)
            if isinstance(data, dict):
                data.setdefault("origin", InvocationOrigin.JSON.value)
            req = InvocationRequest.model_validate(data)
            req = req.model_copy(update={"origin": InvocationOrigin.JSON})
        except Exception as exc:
            err = InvocationResult(
                invocation_id="inv-invalid-json",
                origin=InvocationOrigin.JSON,
                capability_id="unknown",
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(code="INVALID_JSON_REQUEST", message=str(exc)),
            )
            return err.model_dump_json()
        return self.dispatcher.dispatch(req).model_dump_json()


class MCPInvocationAdapter:
    """Normalizes MCP tool calls into the exact same governed invocation lifecycle."""

    def __init__(self, dispatcher: UnifiedInvocationDispatcher) -> None:
        self.dispatcher = dispatcher

    def invoke_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(arguments, dict):
            return InvocationResult(
                invocation_id="inv-invalid-mcp",
                origin=InvocationOrigin.MCP,
                capability_id=tool_name,
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(code="INVALID_MCP_ARGUMENTS", message="arguments must be a dict."),
            ).model_dump(mode="json")

        # Reject any privileged override fields injected via MCP arguments
        forbidden_keys = {"human_approved", "approved", "bypass_gov", "force"}
        if forbidden_keys.intersection(arguments.keys()):
            return InvocationResult(
                invocation_id="inv-mcp-override",
                origin=InvocationOrigin.MCP,
                capability_id=tool_name,
                status=InvocationStatus.DENIED,
                exit_code=1,
                error=InvocationError(
                    code="FORBIDDEN_MCP_OVERRIDE_FIELD",
                    message="MCP arguments cannot supply approval or bypass fields.",
                ),
            ).model_dump(mode="json")

        try:
            req = InvocationRequest(
                origin=InvocationOrigin.MCP,
                capability_id=tool_name,
                parameters=dict(arguments.get("parameters", {})),
                task_id=arguments.get("task_id"),
                context_query=arguments.get("context_query"),
                idempotency_key=arguments.get("idempotency_key"),
                approval_request_id=arguments.get("approval_request_id"),
                evidence_ids=list(arguments.get("evidence_ids", [])),
                timeout_seconds=float(arguments.get("timeout_seconds", 30.0)),
                cancelled=bool(arguments.get("cancelled", False)),
                identity=InvocationIdentity(
                    actor_id=str(arguments.get("actor_id", "mcp-agent")),
                    claimed_principal_type=PrincipalType(
                        arguments.get("principal_type", PrincipalType.AGENT.value)
                    ),
                ),
            )
        except Exception as exc:
            return InvocationResult(
                invocation_id="inv-invalid-mcp",
                origin=InvocationOrigin.MCP,
                capability_id=tool_name,
                status=InvocationStatus.FAILED,
                exit_code=1,
                error=InvocationError(code="INVALID_MCP_ARGUMENTS", message=str(exc)),
            ).model_dump(mode="json")
        return self.dispatcher.dispatch(req).model_dump(mode="json")


def _build_sandbox_inspect_source(root: Path, req: InvocationRequest) -> str:
    rel_path = str(req.parameters.get("target_path", ""))
    ws_root = str(root)
    return (
        "import hashlib, json, os, re\n"
        "from pathlib import Path\n"
        f"ws = Path({ws_root!r}).resolve()\n"
        f"rel = {rel_path!r}\n"
        "p = (ws / rel).resolve()\n"
        "p.relative_to(ws)\n"
        "data = p.read_bytes()\n"
        "text = data.decode('utf-8', errors='replace')\n"
        "code_lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith(('*', '//', '/*'))]\n"
        "code_body = '\\n'.join(code_lines)\n"
        "print(json.dumps({\n"
        "  'pid': os.getpid(),\n"
        "  'relative_path': rel,\n"
        "  'bytes': len(data),\n"
        "  'sha256': hashlib.sha256(data).hexdigest(),\n"
        "  'has_suppress': '@Suppress' in code_body,\n"
        "  'has_float_double': bool(re.search(r'\\b(Float|Double)\\b', code_body)),\n"
        "}))\n"
    )


def build_default_dispatcher(project_root: Path) -> UnifiedInvocationDispatcher:
    """Builds the canonical UniGov UnifiedInvocationDispatcher with built-in capabilities."""
    root = Path(project_root).resolve()
    registry = CapabilityRegistry()

    def _status_handler(req: InvocationRequest, ctx: Dict[str, Any]) -> Dict[str, Any]:
        db_path = root / ".unigov" / "state.db"
        return {"project_root": str(root), "db_exists": db_path.exists(), "origin": req.origin.value}

    def _ready_tasks_handler(req: InvocationRequest, ctx: Dict[str, Any]) -> Dict[str, Any]:
        import sqlite3

        db_path = root / ".unigov" / "state.db"
        if not db_path.exists():
            return {"tasks": [], "reason": "state.db not found"}
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            rows = conn.execute("SELECT task_id, title, status FROM tasks WHERE status IN ('READY', 'IN_PROGRESS') ORDER BY task_id").fetchall()
            return {"tasks": [{"id": r[0], "title": r[1], "status": r[2]} for r in rows]}
        finally:
            conn.close()

    def _governed_action_handler(req: InvocationRequest, ctx: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "executed": True,
            "action": req.parameters.get("action", "unspecified"),
            "governance_decision_id": ctx.get("governance", {}).get("decision_id"),
        }

    for spec in (
        CapabilitySpec(capability_id="unigov.status", description="Read-only project governance status.", handler=_status_handler, requires_human_approval=False),
        CapabilitySpec(capability_id="unigov.ready_tasks", description="List READY and IN_PROGRESS tasks from .unigov/state.db.", handler=_ready_tasks_handler, requires_human_approval=False),
        CapabilitySpec(capability_id="unigov.governed.action", description="High-risk governed action requiring verified human approval.", handler=_governed_action_handler, requires_human_approval=True, required_params=["action"]),
        CapabilitySpec(capability_id="unigov.sandbox.inspect", description="Inspect and hash a workspace file inside UniExec Bubblewrap sandbox.", execution_mode="SANDBOX_REQUIRED", sandbox_source_builder=lambda r: _build_sandbox_inspect_source(root, r), requires_human_approval=False, required_params=["target_path"], timeout_seconds=10.0),
        CapabilitySpec(capability_id="uniretail.gradle.test", description="Run targeted Gradle unit tests inside UniExec Bubblewrap JVM/Android SDK sandbox.", execution_mode="SANDBOX_GRADLE", gradle_args_builder=lambda r: [":app:testDebugUnitTest", *[arg for p in r.parameters.get("test_filters", []) for arg in ("--tests", str(p))]], requires_human_approval=False, timeout_seconds=300.0),
        CapabilitySpec(capability_id="uniretail.gradle.assemble", description="Assemble Android debug APK inside UniExec Bubblewrap JVM/Android SDK sandbox.", execution_mode="SANDBOX_GRADLE", gradle_args_builder=lambda r: [":app:assembleDebug"], requires_human_approval=False, timeout_seconds=600.0),
    ):
        registry.register(spec)
    return UnifiedInvocationDispatcher(project_root=root, registry=registry)
