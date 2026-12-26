"""
UPIS Phase 6.2: Thin Ownership-Preserving Ecosystem Adapters:
- UniWatchAdapter: Converts trusted filesystem observations -> proposals (never marks verified).
- UniVerifyAdapter: Converts UniVerify verification results -> evidence proposals (never self-approves).
- UniExecAdapter: Converts UniExec execution outcomes -> implementation evidence proposals (never marks verified).
- UniBusAdapter: Connects UPIS as a governed signed publisher & idempotent consumer on UniBus.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.models import EventProcessingResult, UpisEventEnvelope
from unimemory.project_intelligence.event_security import (
    EventKeyProvider,
    EventSecurityProcessor,
    SigningKeyRecord,
    sign_event_envelope,
)
from unimemory.project_intelligence.proposals import KnowledgeProposalManager




def _connection_database_path(conn: sqlite3.Connection) -> Path | None:
    rows = conn.execute("PRAGMA database_list").fetchall()
    for row in rows:
        if str(row[1]) == "main" and str(row[2]).strip():
            return Path(str(row[2])).resolve()
    return None


def _validate_adapter_binding(
    conn: sqlite3.Connection,
    *,
    project_scope: str | None,
    expected_database_path: Path | str | None,
) -> tuple[str | None, Path | None]:
    """Bind an event adapter to one project scope and one physical SQLite database."""
    scope = project_scope.strip() if isinstance(project_scope, str) else None
    if project_scope is not None and not scope:
        raise ValueError("project_scope must be a non-empty project ID")
    actual_path = _connection_database_path(conn)
    expected_path = Path(expected_database_path).resolve() if expected_database_path is not None else actual_path
    if expected_database_path is not None and actual_path != expected_path:
        raise PermissionError("UPIS adapter connection does not match its expected project database")
    if scope is not None and expected_path is None:
        raise PermissionError("Project-scoped UPIS adapter requires a file-backed SQLite database")
    return scope, expected_path


def _assert_project_id(project_id: str, project_scope: str | None) -> None:
    if project_scope is not None and project_id != project_scope:
        raise PermissionError(
            f"UPIS event project '{project_id}' does not match adapter scope '{project_scope}'"
        )


def _assert_event_scope(envelope: UpisEventEnvelope, project_scope: str | None) -> None:
    if project_scope is not None and envelope.project_id != project_scope:
        raise PermissionError(
            f"UPIS event project '{envelope.project_id}' does not match adapter scope '{project_scope}'"
        )


def _confined_relpath(project_root: Path, raw_path: str | Path) -> str:
    root = project_root.resolve()
    p = Path(raw_path)
    candidate = (root / p).resolve() if not p.is_absolute() else p.resolve()
    if candidate.is_symlink():
        raise PermissionError(f"Symlink escape denied: {raw_path}")
    return candidate.relative_to(root).as_posix()


class UniWatchAdapter:
    """Converts trusted UniWatch file events & FileWatchAuditResult into governed proposals."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        project_root: Path | str | None = None,
        *,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ) -> None:
        self.conn = conn
        self.project_scope, self.expected_database_path = _validate_adapter_binding(
            conn, project_scope=project_scope, expected_database_path=expected_database_path
        )
        self.project_root = Path(project_root).resolve() if project_root else None
        self.proposals = KnowledgeProposalManager(
            conn,
            project_scope=self.project_scope,
            expected_database_path=self.expected_database_path,
        )

    def build_signed_event_from_audit(
        self,
        *,
        audit_result: Any,
        project_id: str,
        project_root: Path | str,
        key_record: SigningKeyRecord,
        source_instance: str = "uniwatch-local",
        sequence_number: int | None = None,
    ) -> UpisEventEnvelope:
        """Build a signed UPIS event directly from a real `UniWatch` `FileWatchAuditResult`."""
        _assert_project_id(project_id, self.project_scope)
        root = Path(project_root).resolve()
        rel = _confined_relpath(root, audit_result.file_path)
        fpath = root / rel
        if not audit_result.is_passed:
            return sign_event_envelope(
                event_type="watch.syntax_violation",
                source_module="uniwatch",
                source_instance=source_instance,
                project_id=project_id,
                aggregate_id=rel,
                sequence_number=sequence_number,
                payload={"file_path": rel, "errors": list(audit_result.errors), "warnings": list(audit_result.warnings)},
                key_record=key_record,
                provenance={"rel_path": rel, "scanner": "uniwatch"},
            )
        content_hash = hashlib.sha256(fpath.read_bytes()).hexdigest() if fpath.is_file() else ""
        return sign_event_envelope(
            event_type="watch.source_changed",
            source_module="uniwatch",
            source_instance=source_instance,
            project_id=project_id,
            aggregate_id=rel,
            sequence_number=sequence_number,
            payload={"file_path": rel, "content_hash": content_hash, "warnings": list(audit_result.warnings)},
            key_record=key_record,
            provenance={"rel_path": rel, "content_hash": content_hash, "scanner": "uniwatch"},
        )

    def handle_event(self, envelope: UpisEventEnvelope) -> str:
        """Handle a verified `watch.*` event; returns staged `proposal_id` or `''`."""
        _assert_event_scope(envelope, self.project_scope)
        if envelope.event_type in ("watch.monitoring_error", "watch.syntax_violation", "watch.source_deleted"):
            return ""
        raw_fp = str(envelope.payload.get("file_path", "")).strip()
        if not raw_fp or self.project_root is None or not self.project_root.is_dir():
            return ""
        rel = _confined_relpath(self.project_root, raw_fp)
        fpath = self.project_root / rel
        if not fpath.is_file():
            return ""

        live_hash = hashlib.sha256(fpath.read_bytes()).hexdigest()
        existing_src = self.conn.execute(
            "SELECT content_hash FROM project_sources WHERE project_scope = ? AND relative_path = ? AND deleted_at IS NULL",
            (envelope.project_id, rel),
        ).fetchone()
        if existing_src and str(existing_src["content_hash"]) == live_hash:
            return ""

        staged = self.proposals.stage_document_proposal(
            project_scope=envelope.project_id,
            project_root=self.project_root,
            relative_path=rel,
            actor_id="adapter:uniwatch",
        )
        return str(staged["proposal_id"])


class UniVerifyAdapter:
    """Converts authentic UniVerify results & manifests into verification evidence proposals."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ) -> None:
        self.conn = conn
        self.project_scope, self.expected_database_path = _validate_adapter_binding(
            conn, project_scope=project_scope, expected_database_path=expected_database_path
        )
        self.proposals = KnowledgeProposalManager(
            conn,
            project_scope=self.project_scope,
            expected_database_path=self.expected_database_path,
        )

    def build_signed_event_from_gate_result(
        self,
        *,
        gate_result: Any,
        manifest: Any | None = None,
        target: str,
        project_id: str,
        key_record: SigningKeyRecord,
        source_instance: str = "univerify-gatekeeper",
        sequence_number: int | None = None,
    ) -> UpisEventEnvelope:
        """Build a signed UPIS event directly from `Gatekeeper.verify_code_with_evidence()`."""
        _assert_project_id(project_id, self.project_scope)
        ver_id = str(getattr(gate_result, "verification_id", None) or "uv-unknown")
        decision_status = str(
            getattr(gate_result, "decision_status", None)
            or ("PASS" if getattr(gate_result, "is_passed", False) else "FAIL")
        )
        evt_type = "verify.passed" if decision_status == "PASS" and getattr(gate_result, "is_passed", False) else "verify.failed"
        payload: dict[str, Any] = {
            "verification_id": ver_id,
            "decision_status": decision_status,
            "overall_verdict": str(getattr(gate_result, "overall_verdict", "")),
            "target": target,
            "blockers": list(getattr(gate_result, "blockers", [])),
            "manifest_digest": str(getattr(gate_result, "manifest_digest", "") or getattr(manifest, "manifest_digest", "")),
            "verified_at": datetime.now(UTC).isoformat(),
        }
        return sign_event_envelope(
            event_type=evt_type,
            source_module="univerify",
            source_instance=source_instance,
            project_id=project_id,
            aggregate_id=target,
            sequence_number=sequence_number,
            payload=payload,
            key_record=key_record,
            provenance={"authority": "univerify", "verification_id": ver_id},
        )

    def handle_event(self, envelope: UpisEventEnvelope) -> str:
        """Stage verification evidence proposal without auto-approving or mutating history directly."""
        _assert_event_scope(envelope, self.project_scope)
        if envelope.event_type in ("verify.started", "verify.unavailable"):
            return ""
        ver_id = str(envelope.payload.get("verification_id", envelope.event_id))
        target = str(envelope.payload.get("target") or envelope.aggregate_id or "").strip()
        if not target:
            return ""
        decision_status = str(envelope.payload.get("decision_status", "")).upper()
        passed = envelope.event_type == "verify.passed" and decision_status == "PASS"
        evidence_doc = {
            "target": target,
            "verifies": target,
            "verification_id": ver_id,
            "status": "PASSED" if passed else "FAILED",
            "decision_status": decision_status,
            "failed": 0 if passed else max(1, len(envelope.payload.get("blockers", []))),
            "verified_at": envelope.payload.get("verified_at") or envelope.occurred_at,
            "manifest_digest": envelope.payload.get("manifest_digest", ""),
            "blockers": envelope.payload.get("blockers", []),
            "summary": f"UniVerify {decision_status} ({ver_id}) for {target}",
        }
        staged = self.proposals.stage_evidence_proposal(
            project_scope=envelope.project_id,
            source_path=f"event://univerify/{ver_id}.json",
            raw_text=json.dumps(evidence_doc, sort_keys=True),
            actor_id="adapter:univerify",
        )
        return str(staged["proposal_id"])


class UniExecAdapter:
    """Converts UniExec execution results into implementation/runtime proposals (never verification proof)."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ) -> None:
        self.conn = conn
        self.project_scope, self.expected_database_path = _validate_adapter_binding(
            conn, project_scope=project_scope, expected_database_path=expected_database_path
        )
        self.proposals = KnowledgeProposalManager(
            conn,
            project_scope=self.project_scope,
            expected_database_path=self.expected_database_path,
        )

    def build_signed_event_from_execution(
        self,
        *,
        execution_result: Any,
        project_id: str,
        aggregate_id: str,
        key_record: SigningKeyRecord,
        source_instance: str = "uniexec-runtime",
        sequence_number: int | None = None,
    ) -> UpisEventEnvelope:
        """Build a signed UPIS event directly from `UniExecEngine.execute()`."""
        _assert_project_id(project_id, self.project_scope)
        status_str = str(getattr(execution_result.status, "value", execution_result.status)).upper()
        evt_map = {
            "SUCCESS": "exec.completed",
            "BLOCKED": "exec.blocked",
            "ERROR": "exec.failed",
            "TIMEOUT": "exec.failed",
            "CANCELLED": "exec.cancelled",
        }
        evt_type = evt_map.get(status_str, "exec.evidence_produced")
        payload = {
            "task_id": str(execution_result.task_id),
            "status": status_str,
            "decision_id": str(execution_result.decision_id or ""),
            "error_code": str(execution_result.error_code or ""),
            "error_message": str(execution_result.error_message or ""),
            "duration_ms": float(getattr(execution_result, "duration_ms", 0.0)),
            "target": aggregate_id or str(execution_result.task_id),
        }
        return sign_event_envelope(
            event_type=evt_type,
            source_module="uniexec",
            source_instance=source_instance,
            project_id=project_id,
            aggregate_id=aggregate_id or str(execution_result.task_id),
            sequence_number=sequence_number,
            payload=payload,
            key_record=key_record,
            provenance={"authority": "uniexec", "task_id": str(execution_result.task_id)},
        )

    def handle_event(self, envelope: UpisEventEnvelope) -> str:
        """Stage implementation runtime evidence ONLY (explicitly never marks requirement VERIFIED)."""
        _assert_event_scope(envelope, self.project_scope)
        if envelope.event_type == "exec.started":
            return ""
        task_id = str(envelope.payload.get("task_id", envelope.aggregate_id))
        target = str(envelope.payload.get("target") or envelope.aggregate_id or task_id).strip()
        exec_status = str(envelope.payload.get("status", "")).upper()
        evidence_doc = {
            "target": target,
            "implements": target,
            "task_id": task_id,
            "execution_status": exec_status,
            "decision_id": envelope.payload.get("decision_id", ""),
            "error_code": envelope.payload.get("error_code", ""),
            "verification_inferred": False,
            "summary": f"UniExec runtime outcome={exec_status} for task={task_id} (NOT requirement verification)",
        }
        staged = self.proposals.stage_evidence_proposal(
            project_scope=envelope.project_id,
            source_path=f"event://uniexec/{envelope.event_id}.json",
            raw_text=json.dumps(evidence_doc, sort_keys=True),
            actor_id="adapter:uniexec",
        )
        return str(staged["proposal_id"])


class UniBusAdapter:
    """Governed signed consumer & publisher operating directly atop UniBus transport."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        bus: Any,
        key_provider: EventKeyProvider,
        project_root: Path | str | None = None,
        authorized_projects: set[str] | None = None,
        max_retries: int = 3,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ) -> None:
        self.conn = conn
        inferred_scope = project_scope
        if inferred_scope is None and authorized_projects is not None:
            if len(authorized_projects) == 1:
                inferred_scope = next(iter(authorized_projects))
            elif len(authorized_projects) > 1:
                raise ValueError(
                    "Multi-project UniBusAdapter requires an explicit project_scope and one registry-bound database per adapter"
                )
        self.project_scope, self.expected_database_path = _validate_adapter_binding(
            conn, project_scope=inferred_scope, expected_database_path=expected_database_path
        )
        if self.project_scope is not None and authorized_projects is not None and self.project_scope not in authorized_projects:
            raise PermissionError("UPIS adapter scope is not included in authorized_projects")
        self.bus = bus
        self.processor = EventSecurityProcessor(
            conn,
            key_provider,
            authorized_projects=authorized_projects,
            max_retries=max_retries,
        )
        self.watch_adapter = UniWatchAdapter(
            conn, project_root=project_root, project_scope=self.project_scope,
            expected_database_path=self.expected_database_path,
        )
        self.verify_adapter = UniVerifyAdapter(
            conn, project_scope=self.project_scope, expected_database_path=self.expected_database_path
        )
        self.exec_adapter = UniExecAdapter(
            conn, project_scope=self.project_scope, expected_database_path=self.expected_database_path
        )

    def publish_signed_envelope(self, envelope: UpisEventEnvelope, *, priority: str = "NORMAL") -> str:
        """Publish a signed UPIS event envelope onto UniBus without replacing UniBus transport."""
        _assert_event_scope(envelope, self.project_scope)
        from unibus.models import EventPriority

        prio = getattr(EventPriority, priority.upper(), EventPriority.NORMAL)
        rec = self.bus.publish_event(
            topic=envelope.event_type,
            payload=envelope.model_dump(),
            priority=prio,
            event_id=envelope.event_id,
        )
        return str(rec.event_id)

    def _dispatch_authenticated(self, envelope: UpisEventEnvelope) -> str:
        if envelope.source_module == "uniwatch":
            return self.watch_adapter.handle_event(envelope)
        if envelope.source_module == "univerify":
            return self.verify_adapter.handle_event(envelope)
        if envelope.source_module == "uniexec":
            return self.exec_adapter.handle_event(envelope)
        return ""

    def drain_topic(
        self,
        *,
        topic_pattern: str | None = None,
        consumer_name: str = "upis-consumer",
        limit: int = 50,
    ) -> list[EventProcessingResult]:
        """Claim pending UniBus events, verify signatures/schemas, dispatch idempotently, and resolve/nack."""
        results: list[EventProcessingResult] = []
        for _ in range(limit):
            bus_rec = self.bus.claim_next_event(consumer_name, topic=topic_pattern)
            if bus_rec is None:
                break
            raw_payload = bus_rec.get_payload()
            try:
                envelope = UpisEventEnvelope(**raw_payload)
            except Exception as exc:
                self.bus.resolve_event(bus_rec.event_id)
                results.append(
                    EventProcessingResult(
                        event_id=bus_rec.event_id,
                        event_type=bus_rec.topic,
                        project_id=str(raw_payload.get("project_id", "UNKNOWN")),
                        status="INVALID_SCHEMA",
                        state_history=["RECEIVED", "INVALID_SCHEMA"],
                        error_code="ENVELOPE_DESERIALIZATION_ERROR",
                        error_message=str(exc)[:300],
                    )
                )
                continue

            res = self.processor.process_event(envelope, handler=self._dispatch_authenticated)
            if res.retryable and res.status == "RETRY_PENDING":
                self.bus.nack_event(bus_rec.event_id, agent_name=consumer_name)
            else:
                self.bus.resolve_event(bus_rec.event_id)
            results.append(res)
        return results
