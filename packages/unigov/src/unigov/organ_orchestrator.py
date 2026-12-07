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
import hmac
import json
import os
import sqlite3
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from unigov.db import compute_task_revision
from unigov.organ_contracts import (
    OrganEvidenceItem,
    OrganInvocationEnvelope,
    OrganLifecycleState,
    OrganResponseEnvelope,
    OrganResponseStatus,
)
from unigov.organ_registry import (
    OrganRegistry,
    OrganRegistryError,
    OrganUnavailableError,
)

DEFAULT_ALLOWED_ACTORS: frozenset[str] = frozenset(
    {
        "unigov-system",
        "orchestrator",
        "human-operator",
        "antigravity-agent",
    }
)


@dataclass(frozen=True)
class OrchestratedPipelineResult:
    """Aggregated outcome of a multi-organ intelligence pipeline run."""

    task_id: str
    task_revision: str
    correlation_id: str
    pipeline_status: str  # SUCCESS | PARTIAL | FAILED
    responses: dict[str, OrganResponseEnvelope]
    evidence: tuple[OrganEvidenceItem, ...]
    failed_organs: tuple[str, ...]
    bus_events_emitted: int


def issue_governance_token(
    secret: bytes,
    *,
    organ_id: str,
    capability: str,
    task_id: str,
    task_revision: str,
    actor: str,
) -> str:
    """Issue an HMAC-SHA256 authorization token bound to task, revision, capability, and actor."""
    msg = f"{organ_id}|{capability}|{task_id}|{task_revision}|{actor}".encode()
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_governance_token(
    secret: bytes,
    token: str,
    *,
    organ_id: str,
    capability: str,
    task_id: str,
    task_revision: str,
    actor: str,
) -> bool:
    """Constant-time verification of a governance authorization token."""
    expected = issue_governance_token(
        secret,
        organ_id=organ_id,
        capability=capability,
        task_id=task_id,
        task_revision=task_revision,
        actor=actor,
    )
    return hmac.compare_digest(token.strip(), expected)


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
        if not isinstance(topic, str) or not topic.strip():
            return False, "Malformed UniBus topic"
        try:
            json.dumps(payload, sort_keys=True)
        except (TypeError, ValueError) as exc:
            return False, f"Malformed UniBus payload: {exc}"
        if self._bus is None:
            return (not self._require_bus), ("UniBus not configured" if self._require_bus else None)
        try:
            self._bus.publish_event(topic=topic, payload=payload, event_id=event_id)
            return True, None
        except Exception as exc:  # noqa: BLE001 — UniBus transport isolation boundary; recorded in bus_err/audit
            return False, f"{type(exc).__name__}: {exc}"

    def _persist_audit_log(
        self,
        *,
        task_id: str | None,
        check_type: str,
        passed: bool,
        details: dict[str, Any],
    ) -> tuple[bool, str | None]:
        try:
            snippet = json.dumps(details, sort_keys=True)[:4000]
            with self._conn:
                self._conn.execute(
                    "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, ?, ?)",
                    (task_id, check_type, 1 if passed else 0, snippet),
                )
            return True, None
        except (sqlite3.Error, TypeError, ValueError) as exc:
            return False, f"{type(exc).__name__}: {exc}"

    def _rejected_response(
        self,
        envelope: OrganInvocationEnvelope,
        *,
        status: OrganResponseStatus,
        error_code: str,
        error_message: str,
        audit_task_id: str | None,
    ) -> OrganResponseEnvelope:
        response = OrganResponseEnvelope(
            organ_id=envelope.organ_id,
            capability=envelope.capability,
            status=status,
            correlation_id=envelope.correlation_id,
            idempotency_key=envelope.idempotency_key,
            task_id=envelope.task_id,
            task_revision=envelope.task_revision,
            data={},
            error_code=error_code,
            error_message=error_message,
        )
        self._persist_audit_log(
            task_id=audit_task_id,
            check_type=f"ORGAN_{envelope.organ_id.upper()}",
            passed=False,
            details={
                "correlation_id": envelope.correlation_id,
                "capability": envelope.capability,
                "actor": envelope.actor,
                "status": status.value,
                "error_code": error_code,
                "error_message": error_message,
            },
        )
        return response

    def invoke(self, envelope: OrganInvocationEnvelope) -> OrganResponseEnvelope:
        """Invoke a single cognitive organ under full UniGov governance."""
        # 1. Actor authorization & anti-spoofing checks
        registered_organs = {item["organ_id"] for item in self._registry.discover(include_unavailable=True)}
        if envelope.actor in registered_organs or envelope.actor == envelope.organ_id:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="SELF_AUTHORIZATION_FORBIDDEN",
                error_message=f"Organ '{envelope.actor}' cannot act as an authoritative governance actor",
                audit_task_id=None,
            )
        for spoof_key in ("actor", "authorized_by", "claimed_by"):
            if spoof_key in envelope.payload and envelope.payload[spoof_key] != envelope.actor:
                return self._rejected_response(
                    envelope,
                    status=OrganResponseStatus.REJECTED,
                    error_code="ACTOR_SPOOF_ATTEMPT",
                    error_message=f"Payload field '{spoof_key}' does not match envelope actor '{envelope.actor}'",
                    audit_task_id=None,
                )
        if envelope.actor not in self._allowed_actors:
            return self._rejected_response(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="UNAUTHORIZED_ACTOR",
                error_message=f"Actor '{envelope.actor}' is not authorized to invoke organs",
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
            if self._authorization_verifier is not None:
                auth_ok, auth_reason = self._authorization_verifier(envelope, cap_spec, row)
            else:
                token_valid = verify_governance_token(
                    self._governance_secret,
                    envelope.authorization_token,
                    organ_id=envelope.organ_id,
                    capability=envelope.capability,
                    task_id=envelope.task_id,
                    task_revision=envelope.task_revision,
                    actor=envelope.actor,
                )
                has_active_lease = False
                row_cols = set(row.keys())
                if (
                    "claimed_by" in row_cols
                    and row["claimed_by"] == envelope.actor
                    and row["lease_expires_at"]
                ):
                    exp_row = self._conn.execute(
                        "SELECT datetime(?) > datetime('now') AS active",
                        (row["lease_expires_at"],),
                    ).fetchone()
                    has_active_lease = bool(exp_row and exp_row["active"])
                auth_ok = token_valid or has_active_lease
                auth_reason = (
                    "ok"
                    if auth_ok
                    else "Authorization token failed canonical HMAC verification and actor holds no active task lease"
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
            return response
        except Exception as exc:  # noqa: BLE001 — fail-closed organ crash boundary; marks FAILED & audits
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
