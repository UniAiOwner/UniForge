"""Governed Organ Orchestrator for UniGov 2.1 U2 Five Organs Integration.

Routes all cognitive organ invocations through UniGov governance checks:
- Actor authorization & spoof rejection
- Authoritative task & revision verification (`compute_task_revision`)
- Idempotency deduplication
- Bounded timeout & fail-closed malformed-output validation
- UniBus event emission with correlation IDs
- Mandatory `audit_logs` persistence (fail-closed if audit write fails)
- Deterministic failure isolation (never mutates `tasks.status` or fakes completion)
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import os
import sqlite3
import threading
import uuid
from collections.abc import Callable
from typing import Any

from unigov.db import compute_task_revision
from unigov.organ_contracts import (
    OrganEvidenceItem,
    OrganInvocationEnvelope,
    OrganLifecycleState,
    OrganResponseEnvelope,
    OrganResponseStatus,
)
from unigov.organ_orchestrator_auth import (
    DEFAULT_ALLOWED_ACTORS,
    OrchestratedPipelineResult,
    build_rejected_response,
    emit_bus_event,
    issue_governance_token,
    persist_audit_log,
    validate_invocation_actor,
    verify_capability_authorization,
    verify_governance_token,
)
from unigov.organ_registry import (
    OrganRegistry,
    OrganRegistryError,
    OrganUnavailableError,
)

__all__ = [
    "DEFAULT_ALLOWED_ACTORS",
    "GovernedOrganOrchestrator",
    "OrchestratedPipelineResult",
    "issue_governance_token",
    "verify_governance_token",
]


class GovernedOrganOrchestrator:
    """Authoritative governance mediator between tasks, organs, UniBus, and audit_logs.

    UniBus delivery & retry semantics:
    - Deterministic `event_id` per (task_id, task_revision, correlation_id, idempotency_key, topic)
      prevents duplicate event creation on replay.
    - When `require_bus=True`, transport failures fail closed (`UNIBUS_PUBLISH_FAILED`).
    - When `require_bus=False`, transport failures are recorded in `audit_logs` (`bus_warning`)
      without falsely claiming bus delivery.
    """

    def __init__(
        self,
        db_conn: sqlite3.Connection,
        registry: OrganRegistry,
        *,
        bus: Any | None = None,
        allowed_actors: frozenset[str] | None = None,
        require_bus: bool = False,
        governance_secret: bytes | None = None,
        authorization_verifier: Callable[[OrganInvocationEnvelope, Any, Any], tuple[bool, str]]
        | None = None,
    ) -> None:
        self._conn = db_conn
        self._registry = registry
        self._bus = bus
        self._allowed_actors = (
            frozenset(allowed_actors) if allowed_actors is not None else DEFAULT_ALLOWED_ACTORS
        )
        self._require_bus = require_bus
        self._governance_secret = (
            governance_secret if governance_secret is not None else os.urandom(32)
        )
        self._authorization_verifier = authorization_verifier
        self._lock = threading.RLock()
        self._idempotency_cache: dict[tuple[str, str, str, str, str], OrganResponseEnvelope] = {}

    def issue_authorization_token(
        self,
        *,
        organ_id: str,
        capability: str,
        task_id: str,
        task_revision: str,
        actor: str,
    ) -> str:
        """Issue a canonical governance token for a specific authorized invocation."""
        return issue_governance_token(
            self._governance_secret,
            organ_id=organ_id,
            capability=capability,
            task_id=task_id,
            task_revision=task_revision,
            actor=actor,
        )

    def _emit_bus_event(
        self,
        topic: str,
        payload: dict[str, Any],
        *,
        event_id: str | None = None,
    ) -> tuple[bool, str | None]:
        return emit_bus_event(self._bus, self._require_bus, topic, payload, event_id=event_id)

    def _persist_audit_log(
        self,
        *,
        task_id: str | None,
        check_type: str,
        passed: bool,
        details: dict[str, Any],
    ) -> tuple[bool, str | None]:
        return persist_audit_log(
            self._conn,
            task_id=task_id,
            check_type=check_type,
            passed=passed,
            details=details,
        )

    def _rejected_response(
        self,
        envelope: OrganInvocationEnvelope,
        *,
        status: OrganResponseStatus,
        error_code: str,
        error_message: str,
        audit_task_id: str | None,
    ) -> OrganResponseEnvelope:
        return build_rejected_response(
            self._conn,
            envelope,
            status=status,
            error_code=error_code,
            error_message=error_message,
            audit_task_id=audit_task_id,
        )

    def _emit_failure_event(self, envelope: OrganInvocationEnvelope, response: OrganResponseEnvelope) -> None:
        self._emit_bus_event(
            "unigov.organ.failed",
            {
                "organ_id": envelope.organ_id,
                "capability": envelope.capability,
                "task_id": envelope.task_id,
                "correlation_id": envelope.correlation_id,
                "status": response.status.value,
                "error_code": response.error_code,
            },
        )

    def invoke(self, envelope: OrganInvocationEnvelope) -> OrganResponseEnvelope:
        """Invoke a single cognitive organ under full UniGov governance."""
        # 1. Actor authorization & anti-spoofing checks
        registered_organs = {item["organ_id"] for item in self._registry.discover(include_unavailable=True)}
        actor_err = validate_invocation_actor(
            envelope,
            registered_organs=registered_organs,
            allowed_actors=self._allowed_actors,
        )
        if actor_err is not None:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code=actor_err[0],
                error_message=actor_err[1],
                audit_task_id=None,
            )

        # 2. Authoritative task & revision verification
        row = self._conn.execute(
            "SELECT * FROM tasks WHERE task_id = ?", (envelope.task_id,)
        ).fetchone()
        if row is None:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="TASK_NOT_FOUND",
                error_message=f"Task '{envelope.task_id}' does not exist in UniGov DB",
                audit_task_id=None,
            )

        expected_revision = compute_task_revision(row)
        if envelope.task_revision != expected_revision:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="STALE_TASK_REVISION",
                error_message=(
                    f"Revision mismatch for '{envelope.task_id}': "
                    f"got '{envelope.task_revision}', expected '{expected_revision}'"
                ),
                audit_task_id=envelope.task_id,
            )

        # 3. Idempotency check
        cache_key = (
            envelope.organ_id,
            envelope.capability,
            envelope.task_id,
            envelope.task_revision,
            envelope.idempotency_key,
        )
        with self._lock:
            cached = self._idempotency_cache.get(cache_key)
            if cached is not None:
                return cached

        # 4. Registry lookup & lifecycle readiness check
        try:
            adapter = self._registry.get_adapter(envelope.organ_id, require_ready=True)
        except OrganUnavailableError as exc:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.UNAVAILABLE,
                error_code="ORGAN_UNAVAILABLE",
                error_message=str(exc),
                audit_task_id=envelope.task_id,
            )
        except OrganRegistryError as exc:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="ORGAN_NOT_REGISTERED",
                error_message=str(exc),
                audit_task_id=envelope.task_id,
            )

        # 5. Capability authorization gate
        cap_spec = next(
            (c for c in adapter.spec.capabilities if c.capability_id == envelope.capability),
            None,
        )
        if cap_spec is None:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="UNSUPPORTED_CAPABILITY",
                error_message=f"Capability '{envelope.capability}' not declared by '{envelope.organ_id}'",
                audit_task_id=envelope.task_id,
            )
        if cap_spec.requires_authorization:
            if not envelope.authorization_token or not envelope.authorization_token.strip():
                return self._rejected_response(
                    envelope,
                    status=OrganResponseStatus.NEEDS_AUTHORIZATION,
                    error_code="AUTHORIZATION_REQUIRED",
                    error_message=f"Capability '{envelope.capability}' requires canonical governance authorization",
                    audit_task_id=envelope.task_id,
                )
            auth_ok, auth_reason = verify_capability_authorization(
                envelope,
                cap_spec,
                row,
                conn=self._conn,
                governance_secret=self._governance_secret,
                authorization_verifier=self._authorization_verifier,
            )
            if not auth_ok:
                return self._rejected_response(
                    envelope,
                    status=OrganResponseStatus.REJECTED,
                    error_code="INVALID_AUTHORIZATION_TOKEN",
                    error_message=auth_reason,
                    audit_task_id=envelope.task_id,
                )

        # 6. Emit invocation event (deterministic event_id for replay dedup)
        invoked_evt_id = hashlib.sha256(
            f"invoked:{envelope.organ_id}:{envelope.capability}:{envelope.task_id}:{envelope.task_revision}:{envelope.correlation_id}:{envelope.idempotency_key}".encode()
        ).hexdigest()[:24]
        bus_ok, bus_err = self._emit_bus_event(
            "unigov.organ.invoked",
            {
                "organ_id": envelope.organ_id,
                "capability": envelope.capability,
                "task_id": envelope.task_id,
                "task_revision": envelope.task_revision,
                "correlation_id": envelope.correlation_id,
                "actor": envelope.actor,
            },
            event_id=f"evt_{invoked_evt_id}",
        )
        if not bus_ok and self._require_bus:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.FAILED,
                error_code="UNIBUS_PUBLISH_FAILED",
                error_message=bus_err or "Failed to publish invocation event to UniBus",
                audit_task_id=envelope.task_id,
            )

        # 7. Bounded timeout execution
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        future = executor.submit(adapter.invoke, envelope)
        try:
            raw_response = future.result(timeout=envelope.timeout_seconds)
        except concurrent.futures.TimeoutError:
            future.cancel()
            executor.shutdown(wait=False, cancel_futures=True)
            self._registry.set_organ_state(
                envelope.organ_id,
                OrganLifecycleState.DEGRADED,
                reason=f"Timeout after {envelope.timeout_seconds}s",
            )
            response = self._rejected_response(
                envelope,
                status=OrganResponseStatus.TIMEOUT,
                error_code="ORGAN_TIMEOUT",
                error_message=f"Organ '{envelope.organ_id}' timed out after {envelope.timeout_seconds}s",
                audit_task_id=envelope.task_id,
            )
            self._emit_failure_event(envelope, response)
            return response
        except Exception as exc:  # fail-closed organ crash boundary; marks FAILED & audits
            executor.shutdown(wait=False)
            self._registry.set_organ_state(
                envelope.organ_id,
                OrganLifecycleState.FAILED,
                reason=f"{type(exc).__name__}: {exc}",
            )
            response = self._rejected_response(
                envelope,
                status=OrganResponseStatus.FAILED,
                error_code="ORGAN_CRASHED",
                error_message=f"{type(exc).__name__}: {exc}",
                audit_task_id=envelope.task_id,
            )
            self._emit_failure_event(envelope, response)
            return response
        finally:
            executor.shutdown(wait=False)

        # 8. Fail-closed malformed response validation
        if not isinstance(raw_response, OrganResponseEnvelope) or (
            raw_response.organ_id != envelope.organ_id
            or raw_response.capability != envelope.capability
            or raw_response.correlation_id != envelope.correlation_id
            or raw_response.task_id != envelope.task_id
            or raw_response.task_revision != envelope.task_revision
        ):
            response = self._rejected_response(
                envelope,
                status=OrganResponseStatus.FAILED,
                error_code="MALFORMED_ORGAN_OUTPUT",
                error_message=f"Organ '{envelope.organ_id}' returned malformed or mismatched response envelope",
                audit_task_id=envelope.task_id,
            )
            self._emit_failure_event(envelope, response)
            return response

        # 9. Emit completion/failure event
        completion_topic = (
            "unigov.organ.completed"
            if raw_response.status == OrganResponseStatus.SUCCESS
            else "unigov.organ.failed"
        )
        bus_ok2, bus_err2 = self._emit_bus_event(
            completion_topic,
            {
                "organ_id": raw_response.organ_id,
                "capability": raw_response.capability,
                "task_id": raw_response.task_id,
                "task_revision": raw_response.task_revision,
                "correlation_id": raw_response.correlation_id,
                "status": raw_response.status.value,
                "evidence_count": len(raw_response.evidence),
            },
        )
        if not bus_ok2 and self._require_bus:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.FAILED,
                error_code="UNIBUS_PUBLISH_FAILED",
                error_message=bus_err2 or "Failed to publish completion event to UniBus",
                audit_task_id=envelope.task_id,
            )

        # 10. Mandatory audit log persistence (fail-closed)
        audit_ok, audit_err = self._persist_audit_log(
            task_id=envelope.task_id,
            check_type=f"ORGAN_{envelope.organ_id.upper()}",
            passed=(raw_response.status == OrganResponseStatus.SUCCESS),
            details={
                "correlation_id": raw_response.correlation_id,
                "capability": raw_response.capability,
                "actor": envelope.actor,
                "status": raw_response.status.value,
                "evidence_count": len(raw_response.evidence),
                "bus_warning": bus_err or bus_err2,
                "error_code": raw_response.error_code,
            },
        )
        if not audit_ok:
            return OrganResponseEnvelope(
                organ_id=envelope.organ_id,
                capability=envelope.capability,
                status=OrganResponseStatus.FAILED,
                correlation_id=envelope.correlation_id,
                idempotency_key=envelope.idempotency_key,
                task_id=envelope.task_id,
                task_revision=envelope.task_revision,
                data={},
                error_code="AUDIT_PERSISTENCE_FAILED",
                error_message=audit_err or "Audit log write failed",
            )

        if raw_response.status == OrganResponseStatus.SUCCESS:
            with self._lock:
                self._idempotency_cache[cache_key] = raw_response

        return raw_response

    def orchestrate_task_intelligence(
        self,
        *,
        task_id: str,
        actor: str = "orchestrator",
        target_file: str | None = None,
        diff_text: str = "",
        correlation_id: str | None = None,
    ) -> OrchestratedPipelineResult:
        """Run all 5 cognitive organs in governed sequence for a task.

        Never mutates `tasks.status`; isolates individual organ failures into
        PARTIAL or FAILED pipeline statuses without faking completion.
        """
        corr_id = correlation_id or str(uuid.uuid4())
        row = self._conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        if row is None:
            raise ValueError(f"Task '{task_id}' not found")
        task_rev = compute_task_revision(row)

        steps: list[tuple[str, str, dict[str, Any]]] = [
            ("cartography", "architecture.scan", {"max_files": 300}),
            ("screen_intel", "screen_intel.scan", {}),
            ("vision_anchor", "vision_anchor.audit", {"max_files": 300}),
            (
                "auto_deliberation",
                "deliberation.evaluate_risk",
                {
                    "file_path": target_file or "README.md",
                    "diff_text": diff_text,
                    "affected_file_count": 1,
                },
            ),
            ("reflexive_learner", "reflexive.synthesize_rules", {"recurrence_threshold": 2}),
        ]

        responses: dict[str, OrganResponseEnvelope] = {}
        evidence_acc: list[OrganEvidenceItem] = []
        failed_organs: list[str] = []
        bus_count = 0

        for organ_id, capability, payload in steps:
            env = OrganInvocationEnvelope(
                organ_id=organ_id,
                capability=capability,
                actor=actor,
                task_id=task_id,
                task_revision=task_rev,
                payload=payload,
                correlation_id=corr_id,
                idempotency_key=f"{corr_id}:{organ_id}:{capability}",
            )
            resp = self.invoke(env)
            responses[organ_id] = resp
            evidence_acc.extend(resp.evidence)
            if resp.status == OrganResponseStatus.SUCCESS:
                bus_count += 2
            else:
                failed_organs.append(organ_id)

        if not failed_organs:
            pipeline_status = "SUCCESS"
        elif len(failed_organs) < len(steps):
            pipeline_status = "PARTIAL"
        else:
            pipeline_status = "FAILED"

        ok_pipe, _ = self._emit_bus_event(
            "unigov.organ.pipeline_completed",
            {
                "task_id": task_id,
                "task_revision": task_rev,
                "correlation_id": corr_id,
                "pipeline_status": pipeline_status,
                "failed_organs": failed_organs,
            },
        )
        if ok_pipe and self._bus is not None:
            bus_count += 1

        return OrchestratedPipelineResult(
            task_id=task_id,
            task_revision=task_rev,
            correlation_id=corr_id,
            pipeline_status=pipeline_status,
            responses=responses,
            evidence=tuple(evidence_acc),
            failed_organs=tuple(failed_organs),
            bus_events_emitted=bus_count,
        )
