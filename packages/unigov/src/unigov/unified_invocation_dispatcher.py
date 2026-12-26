"""Unified Governed Invocation Dispatcher for UF-MA-07."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from unigov.governance_approvals import (
    evaluate_governance_approval,
    verify_governance_decision_in_db,
)
from unigov.progressive_context import (
    ProgressiveContextContract,
    assemble_progressive_context,
)
from unigov.turn_ledger import AgentTurnLedger, TurnStatus, redact_secrets

from .unified_invocation_executors import _UnifiedExecutionMixin
from .unified_invocation_models import (
    INVOCATION_CONTRACT_VERSION,
    CapabilityRegistry,
    InvocationError,
    InvocationRequest,
    InvocationResult,
    InvocationStatus,
    PrincipalType,
    _check_path_params,
    _digest_dict,
)


class UnifiedInvocationDispatcher(_UnifiedExecutionMixin):
    """Single canonical governed execution lifecycle shared by CLI, JSON, and MCP."""

    def __init__(
        self,
        *,
        project_root: Path,
        registry: CapabilityRegistry,
        state_db_path: Path | None = None,
        turn_ledger_db_path: Path | None = None,
        sandbox_enabled: bool = True,
        sandbox_backend_factory: Callable[[Path, float], Any] | None = None,
        unibus_enabled: bool = True,
        uniwatch_enabled: bool = True,
    ) -> None:
        from unigov.operational_lifecycle import (
            UniBusCoordinator,
            UniWatchLifecycleMonitor,
        )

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
        self._idempotency_cache: dict[str, tuple[str, InvocationResult]] = {}

    def _observe_and_publish(
        self,
        req: InvocationRequest,
        *,
        corr_id: str,
        stage: str,
        severity: str,
        topic: str,
        message: str,
        bus_events: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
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
        gov_outcome: dict[str, Any] | None,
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
        turn_id: str | None,
        status: InvocationStatus,
        exit_code: int,
        output: dict[str, Any] | None = None,
        error: InvocationError | None = None,
        gov_outcome: dict[str, Any] | None = None,
        ver_outcome: dict[str, Any] | None = None,
        ctx_diag: dict[str, Any] | None = None,
        execution_mode_used: str = "NONE",
        sandbox_evidence: dict[str, Any] | None = None,
        corr_id: str | None = None,
        bus_events: list[dict[str, Any]] | None = None,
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
        ctx_diag: dict[str, Any] = {}
        if req.context_query:
            contract = ProgressiveContextContract(
                task_id=req.task_id or req.invocation_id,
                task_description=req.context_query,
                project_scope=self.project_root.name,
                stable_prefix=f"Capability: {cap.capability_id}",
            )
            skill_db: Path | None = None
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
                from unigov._pillar_ports import resolve_pillar_symbol
                ProjectRegistry = resolve_pillar_symbol(
                    "unimemory.project_intelligence.registry",
                    "ProjectRegistry",
                )

                project_id = self.project_root.name
                memory_registry = ProjectRegistry(
                    storage_root=self.project_root / ".uniforge"
                )
                registered = memory_registry.get_project(project_id)
                if registered is None:
                    memory_registry.register_project(project_id, self.project_root)
                elif Path(str(registered["project_root"])).resolve() != self.project_root:
                    raise PermissionError(
                        f"UniMemory project '{project_id}' is registered to another workspace"
                    )
                mem_eng = memory_registry.open_project_engine(project_id)
                retriever = mem_eng.retriever
            except (ImportError, OSError, RuntimeError, ValueError, PermissionError):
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
        bus_events: list[dict[str, Any]] = []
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
        sbx_evidence: dict[str, Any] = {}

        handler_out, exec_mode_used, sbx_evidence, exec_early = self._execute_capability(
            req,
            cap,
            turn_id=turn_id,
            gov_res=gov_res,
            ctx_diag=ctx_diag,
            eff_timeout=eff_timeout,
            corr_id=corr_id,
            bus_events=bus_events,
            lease_acquired=lease_acquired,
        )
        if exec_early is not None:
            return exec_early
        assert handler_out is not None

        # 10. Verification & UniWatch File Audit (UniVerify + UniWatch)
        ver_outcome: dict[str, Any] = {"verified": True, "digest": _digest_dict(redact_secrets(handler_out))}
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


