"""
UPIS Phase 3 Knowledge Proposal Staging, Approval Governance & Atomic Integration (`UM-PIE`).

Strict FSM:
  DETECTED -> ANALYZED -> VALIDATED -> PENDING_APPROVAL
  PENDING_APPROVAL -> (APPROVED | REJECTED | DEFERRED)
  DEFERRED -> PENDING_APPROVAL
  APPROVED -> INTEGRATED -> INDEXED

Approval governance:
  - Only explicit authorized actors (`human`, `governor`, `founder`) may approve/reject/defer.
  - Agents CANNOT approve their own proposals.
  - Rejection/deferral never alters `project_knowledge`, `tx_to`, or source history.
  - Integration is all-or-nothing inside `db_transaction` and separable from idempotent FTS5 indexing.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.db import db_transaction, delete_fts_entry, upsert_fts_entry
from unimemory.project_intelligence.comparison import PlanComparator
from unimemory.semantic import SemanticGraphManager

ProposalLifecycleStatus = str

ALLOWED_PROPOSAL_TRANSITIONS: dict[str, set[str]] = {
    "DETECTED": {"ANALYZED"},
    "ANALYZED": {"VALIDATED"},
    "VALIDATED": {"PENDING_APPROVAL"},
    "PENDING_APPROVAL": {"APPROVED", "REJECTED", "DEFERRED"},
    "DEFERRED": {"PENDING_APPROVAL"},
    "APPROVED": {"INTEGRATED"},
    "INTEGRATED": {"INDEXED"},
    "REJECTED": set(),
    "INDEXED": set(),
}

AUTHORIZED_HUMAN_ACTOR_TYPES = frozenset({"human", "governor", "founder"})


class InvalidProposalTransitionError(ValueError):
    """Raised on illegal proposal FSM state transition."""


class ApprovalGovernanceError(PermissionError):
    """Raised when an unauthorized actor (e.g. agent) attempts a governance decision."""


class ProposalIntegrationError(RuntimeError):
    """Raised when proposal preconditions fail during atomic integration."""


def _source_id(project_scope: str, relative_path: str) -> str:
    return f"src-{hashlib.sha256(f'{project_scope}|{relative_path}'.encode()).hexdigest()[:16]}"


def _deterministic_knowledge_id(
    project_scope: str,
    source_id: str,
    entity_type: str,
    canonical_name: str,
    revision: int,
) -> str:
    raw = f"{project_scope}|{source_id}|{entity_type}|{canonical_name.lower()}|r{revision}"
    return f"pk-{hashlib.sha256(raw.encode()).hexdigest()[:16]}"


def _confine_relative_path(project_root: Path, relative_path: str) -> Path:
    root = project_root.resolve()
    candidate = (root / relative_path).resolve()
    if candidate.is_symlink():
        raise PermissionError(f"Symlink escape denied: {relative_path}")
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise PermissionError(f"Path outside confined root: {relative_path}") from exc
    if not candidate.exists() or not candidate.is_file():
        raise FileNotFoundError(f"Source file not found: {candidate}")
    return candidate


class KnowledgeProposalManager:
    """Manages UPIS Phase 3 proposal staging, validation, governance, and atomic integration."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.comparator = PlanComparator(conn)
        self.semantic = SemanticGraphManager(conn)

    def _record_transition(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        from_status: str | None,
        to_status: str,
        actor_id: str,
        note: str,
        now: str,
    ) -> None:
        if from_status is not None:
            allowed = ALLOWED_PROPOSAL_TRANSITIONS.get(from_status, set())
            if to_status not in allowed:
                raise InvalidProposalTransitionError(
                    f"Illegal proposal transition: {from_status} -> {to_status} (allowed: {sorted(allowed)})"
                )
        ev_id = f"plev-{uuid.uuid4().hex[:12]}"
        self.conn.execute(
            """
            INSERT INTO proposal_lifecycle_events (
                event_id, proposal_id, project_scope, from_status, to_status, actor_id, note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (ev_id, proposal_id, project_scope, from_status, to_status, actor_id, note, now),
        )

    def transition_status(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        to_status: str,
        actor_id: str,
        note: str = "",
    ) -> dict[str, Any]:
        """Enforce centralized FSM transition for existing proposals."""
        row = self.conn.execute(
            "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
            (proposal_id, project_scope),
        ).fetchone()
        if not row:
            raise KeyError(f"Proposal '{proposal_id}' not found in project_scope '{project_scope}'.")
        cur_status = row["lifecycle_status"]
        if cur_status == to_status:
            return dict(row)
        now = datetime.now(UTC).isoformat()
        with db_transaction(self.conn, immediate=True):
            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status=cur_status,
                to_status=to_status,
                actor_id=actor_id,
                note=note,
                now=now,
            )
            self.conn.execute(
                "UPDATE knowledge_proposals SET lifecycle_status = ?, updated_at = ? WHERE proposal_id = ?",
                (to_status, now, proposal_id),
            )
        return self.get_proposal(proposal_id, project_scope=project_scope)

    def _persist_analyzed_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        source_doc_id: str,
        source_ver_id: str,
        relative_path: str,
        content_hash: str,
        comparison: dict[str, Any],
        actor_id: str,
    ) -> dict[str, Any]:
        conflict_refs = [
            {
                "canonical_name": c["canonical_name"],
                "conflict_type": c["conflict_type"],
                "existing_knowledge_id": c["existing_knowledge_id"],
            }
            for c in comparison["conflicts"]
        ]
        supersession_refs = [
            {
                "canonical_name": s["canonical_name"],
                "target_knowledge_id": s["existing_knowledge_id"],
            }
            for s in comparison["supersessions"]
        ]
        blocking_reasons: list[str] = []
        if comparison["conflicts"]:
            blocking_reasons.append(f"{len(comparison['conflicts'])} conflict(s) detected")
        if comparison["unresolved_items"]:
            blocking_reasons.append(f"{len(comparison['unresolved_items'])} unresolved item(s) detected")

        validation = {
            "valid": True,
            "has_conflicts": bool(comparison["conflicts"]),
            "has_unresolved": bool(comparison["unresolved_items"]),
            "blocking_reasons": blocking_reasons,
            "item_count": len(comparison["items"]),
        }

        proposal_hash = hashlib.sha256(
            json.dumps(comparison, sort_keys=True).encode("utf-8")
        ).hexdigest()

        if comparison["conflicts"]:
            proposal_type = "CONFLICT_REVIEW"
        elif comparison["supersessions"]:
            proposal_type = "SUPERSESSION"
        elif comparison["unresolved_items"] and len(comparison["unresolved_items"]) == len(comparison["items"]):
            proposal_type = "AMBIGUITY_REVIEW"
        else:
            proposal_type = "KNOWLEDGE_EVOLUTION"

        summary = comparison["explanation"]["why_change_needed"]
        now = datetime.now(UTC).isoformat()

        with db_transaction(self.conn, immediate=True):
            self.conn.execute(
                """
                INSERT INTO knowledge_proposals (
                    proposal_id, project_scope, source_document_id, source_version_id,
                    source_path, source_category, source_content_hash, proposal_type,
                    lifecycle_status, impact_level, proposal_revision, content_hash,
                    summary, explanation_json, comparison_json, conflict_refs_json,
                    supersession_refs_json, validation_json,
                    detected_at, analyzed_at, validated_at, submitted_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'DETECTED', ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    proposal_id,
                    project_scope,
                    source_doc_id,
                    source_ver_id,
                    relative_path,
                    comparison["source_category"],
                    content_hash,
                    proposal_type,
                    comparison["impact_level"],
                    proposal_hash,
                    summary,
                    json.dumps(comparison["explanation"]),
                    json.dumps(comparison),
                    json.dumps(conflict_refs),
                    json.dumps(supersession_refs),
                    json.dumps(validation),
                    now,
                    now,
                    now,
                    now,
                    now,
                    now,
                ),
            )
            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status=None,
                to_status="DETECTED",
                actor_id=actor_id,
                note=f"Detected {relative_path}",
                now=now,
            )
            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status="DETECTED",
                to_status="ANALYZED",
                actor_id=actor_id,
                note=summary,
                now=now,
            )
            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status="ANALYZED",
                to_status="VALIDATED",
                actor_id=actor_id,
                note=f"Blocking reasons: {blocking_reasons}",
                now=now,
            )
            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status="VALIDATED",
                to_status="PENDING_APPROVAL",
                actor_id=actor_id,
                note="Awaiting authorized human approval",
                now=now,
            )
            self.conn.execute(
                "UPDATE knowledge_proposals SET lifecycle_status = 'PENDING_APPROVAL', updated_at = ? WHERE proposal_id = ?",
                (now, proposal_id),
            )

            for item in comparison["items"]:
                op_key = hashlib.sha256(
                    f"{proposal_id}:{item['order']}:{item['recommended_operation']}:{item['canonical_name']}".encode()
                ).hexdigest()[:24]
                op_id = f"op-{op_key[:14]}"
                self.conn.execute(
                    """
                    INSERT INTO proposal_operations (
                        operation_id, proposal_id, project_scope, operation_order, operation_type,
                        target_knowledge_id, target_canonical_name, entity_type, classification,
                        payload_json, status, idempotency_key
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
                    """,
                    (
                        op_id,
                        proposal_id,
                        project_scope,
                        int(item["order"]),
                        item["recommended_operation"],
                        item["existing_knowledge_id"],
                        item["canonical_name"],
                        item["entity_type"],
                        item["classification"],
                        json.dumps(item),
                        op_key,
                    ),
                )

        result = self.get_proposal(proposal_id, project_scope=project_scope)
        result["idempotent_reuse"] = False
        return result

    def stage_document_proposal(
        self,
        *,
        project_scope: str,
        project_root: Path | str,
        relative_path: str,
        actor_id: str = "um-pie-agent",
        as_of_valid_at: str | None = None,
        as_of_tx_at: str | None = None,
    ) -> dict[str, Any]:
        """
        Deterministically detect, analyze, validate, and stage a document change
        as `PENDING_APPROVAL` without mutating authoritative `project_knowledge`.
        """
        root = Path(project_root).resolve()
        target_file = _confine_relative_path(root, relative_path)
        raw_text = target_file.read_text(encoding="utf-8")
        content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
        source_doc_id = _source_id(project_scope, relative_path)
        source_ver_id = f"ver-{hashlib.sha256(f'{source_doc_id}:{content_hash}'.encode()).hexdigest()[:16]}"

        existing = self.conn.execute(
            """
            SELECT * FROM knowledge_proposals
            WHERE project_scope = ? AND source_document_id = ? AND source_content_hash = ?
              AND lifecycle_status != 'REJECTED'
            ORDER BY created_at DESC LIMIT 1
            """,
            (project_scope, source_doc_id, content_hash),
        ).fetchone()
        if existing:
            res = self.get_proposal(existing["proposal_id"], project_scope=project_scope)
            res["idempotent_reuse"] = True
            return res

        now = datetime.now(UTC).isoformat()
        proposal_id = f"prop-{hashlib.sha256(f'{project_scope}:{source_doc_id}:{content_hash}:{now}'.encode()).hexdigest()[:14]}"

        comparison = self.comparator.compare_document(
            project_scope=project_scope,
            relative_path=relative_path,
            raw_text=raw_text,
            source_document_id=source_doc_id,
            source_version_id=source_ver_id,
            as_of_valid_at=as_of_valid_at,
            as_of_tx_at=as_of_tx_at,
        )
        return self._persist_analyzed_proposal(
            proposal_id=proposal_id,
            project_scope=project_scope,
            source_doc_id=source_doc_id,
            source_ver_id=source_ver_id,
            relative_path=relative_path,
            content_hash=content_hash,
            comparison=comparison,
            actor_id=actor_id,
        )

    def stage_evidence_proposal(
        self,
        *,
        project_scope: str,
        source_path: str,
        raw_text: str,
        actor_id: str,
    ) -> dict[str, Any]:
        """
        Stage an ecosystem evidence payload (UniVerify / UniExec) idempotently into
        `PENDING_APPROVAL` without auto-approval.
        """
        content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
        source_doc_id = _source_id(project_scope, source_path)
        source_ver_id = f"ver-{hashlib.sha256(f'{source_doc_id}:{content_hash}'.encode()).hexdigest()[:16]}"

        existing = self.conn.execute(
            """
            SELECT * FROM knowledge_proposals
            WHERE project_scope = ? AND source_document_id = ? AND source_content_hash = ?
              AND lifecycle_status != 'REJECTED'
            ORDER BY created_at DESC LIMIT 1
            """,
            (project_scope, source_doc_id, content_hash),
        ).fetchone()
        if existing:
            res = self.get_proposal(existing["proposal_id"], project_scope=project_scope)
            res["idempotent_reuse"] = True
            return res

        now = datetime.now(UTC).isoformat()
        proposal_id = f"prop-{hashlib.sha256(f'{project_scope}:{source_doc_id}:{content_hash}:{now}'.encode()).hexdigest()[:14]}"
        comparison = self.comparator.compare_document(
            project_scope=project_scope,
            relative_path=source_path,
            raw_text=raw_text,
            source_document_id=source_doc_id,
            source_version_id=source_ver_id,
        )
        return self._persist_analyzed_proposal(
            proposal_id=proposal_id,
            project_scope=project_scope,
            source_doc_id=source_doc_id,
            source_ver_id=source_ver_id,
            relative_path=source_path,
            content_hash=content_hash,
            comparison=comparison,
            actor_id=actor_id,
        )

    def decide_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        decision: str,
        actor_id: str,
        actor_type: str,
        rationale: str = "",
    ) -> dict[str, Any]:
        """Apply an explicit authorized human decision (APPROVED, REJECTED, DEFERRED)."""
        norm_decision = decision.strip().upper()
        if norm_decision not in ("APPROVED", "REJECTED", "DEFERRED"):
            raise ValueError(f"Unsupported proposal decision '{decision}'.")
        norm_actor_type = actor_type.strip().lower()
        clean_actor = actor_id.strip()
        if (
            norm_actor_type not in AUTHORIZED_HUMAN_ACTOR_TYPES
            or not clean_actor
            or clean_actor.lower().startswith(("agent:", "agent-", "adapter:", "system:", "um-pie", "upis-", "bot:"))
        ):
            raise ApprovalGovernanceError(
                f"Actor '{actor_id}' ({actor_type}) cannot govern proposals; authorized human/governor/founder required."
            )

        stager_row = self.conn.execute(
            """
            SELECT actor_id FROM proposal_lifecycle_events
            WHERE proposal_id = ? AND project_scope = ? AND to_status = 'DETECTED'
            ORDER BY created_at ASC LIMIT 1
            """,
            (proposal_id, project_scope),
        ).fetchone()
        if stager_row and str(stager_row["actor_id"]).strip().lower() == clean_actor.lower():
            raise ApprovalGovernanceError(
                f"Self-approval forbidden: actor '{clean_actor}' staged proposal '{proposal_id}'."
            )

        row = self.conn.execute(
            "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
            (proposal_id, project_scope),
        ).fetchone()
        if not row:
            raise KeyError(f"Proposal '{proposal_id}' not found in project_scope '{project_scope}'.")

        cur_status = row["lifecycle_status"]
        if cur_status not in ALLOWED_PROPOSAL_TRANSITIONS or norm_decision not in ALLOWED_PROPOSAL_TRANSITIONS[cur_status]:
            raise InvalidProposalTransitionError(
                f"Cannot decide '{norm_decision}' from lifecycle_status '{cur_status}'."
            )

        now = datetime.now(UTC).isoformat()
        approval_id = f"appr-{uuid.uuid4().hex[:12]}"
        with db_transaction(self.conn, immediate=True):
            self.conn.execute(
                """
                INSERT INTO approval_records (
                    approval_id, proposal_id, project_scope, proposal_revision,
                    content_hash, decision, actor_id, actor_type, rationale, decided_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    approval_id,
                    proposal_id,
                    project_scope,
                    int(row["proposal_revision"]),
                    row["content_hash"],
                    norm_decision,
                    actor_id.strip(),
                    norm_actor_type,
                    rationale,
                    now,
                ),
            )
            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status=cur_status,
                to_status=norm_decision,
                actor_id=actor_id.strip(),
                note=rationale or f"Decision={norm_decision}",
                now=now,
            )
            self.conn.execute(
                "UPDATE knowledge_proposals SET lifecycle_status = ?, resolved_at = ?, updated_at = ? WHERE proposal_id = ?",
                (norm_decision, now, now, proposal_id),
            )
        return self.get_proposal(proposal_id, project_scope=project_scope)

    def reopen_deferred_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        actor_id: str,
        note: str = "Reopened deferred proposal for review",
    ) -> dict[str, Any]:
        return self.transition_status(
            proposal_id=proposal_id,
            project_scope=project_scope,
            to_status="PENDING_APPROVAL",
            actor_id=actor_id,
            note=note,
        )

    def integrate_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        project_root: Path | str | None = None,
        expected_revision: int | None = None,
        expected_content_hash: str | None = None,
        auto_index: bool = True,
        fail_at_stage: str | None = None,
    ) -> dict[str, Any]:
        """
        Atomically integrate an APPROVED proposal into UM-PIE `project_knowledge` inside `db_transaction`.
        Separates transactional integration (`INTEGRATED`) from FTS5 indexing (`INDEXED`).
        """
        row = self.conn.execute(
            "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
            (proposal_id, project_scope),
        ).fetchone()
        if not row:
            raise KeyError(f"Proposal '{proposal_id}' not found in project_scope '{project_scope}'.")

        cur_status = row["lifecycle_status"]
        if cur_status == "INDEXED":
            res = self.get_proposal(proposal_id, project_scope=project_scope)
            res["idempotent_noop"] = True
            return res
        if cur_status == "INTEGRATED":
            if auto_index:
                return self.index_integrated_proposal(
                    proposal_id=proposal_id,
                    project_scope=project_scope,
                    fail_at_stage=fail_at_stage,
                )
            res = self.get_proposal(proposal_id, project_scope=project_scope)
            res["idempotent_noop"] = True
            return res

        if cur_status != "APPROVED":
            raise ProposalIntegrationError(
                f"Integration denied: proposal '{proposal_id}' has lifecycle_status='{cur_status}', requires 'APPROVED'."
            )

        prop_rev = int(row["proposal_revision"])
        prop_hash = row["content_hash"]
        if expected_revision is not None and expected_revision != prop_rev:
            raise ProposalIntegrationError(
                f"Stale revision: expected {expected_revision}, active proposal revision is {prop_rev}."
            )
        if expected_content_hash is not None and expected_content_hash != prop_hash:
            raise ProposalIntegrationError("Stale approval content_hash mismatch.")

        approval = self.conn.execute(
            """
            SELECT * FROM approval_records
            WHERE proposal_id = ? AND project_scope = ? AND decision = 'APPROVED'
              AND proposal_revision = ? AND content_hash = ?
            ORDER BY decided_at DESC LIMIT 1
            """,
            (proposal_id, project_scope, prop_rev, prop_hash),
        ).fetchone()
        if not approval:
            raise ProposalIntegrationError(
                f"Missing matching human approval_record for proposal '{proposal_id}' rev={prop_rev}."
            )

        validation = json.loads(row["validation_json"])
        if not validation.get("valid", False):
            raise ProposalIntegrationError("Proposal failed validation gate.")
        if validation.get("blocking_reasons"):
            raise ProposalIntegrationError(
                f"Unresolved blocking conditions prevent integration: {validation['blocking_reasons']}"
            )

        if project_root is not None and not str(row["source_path"]).startswith("event://"):
            root = Path(project_root).resolve()
            src_file = _confine_relative_path(root, row["source_path"])
            live_hash = hashlib.sha256(src_file.read_bytes()).hexdigest()
            if live_hash != row["source_content_hash"]:
                raise ProposalIntegrationError(
                    f"Stale proposal: source file '{row['source_path']}' changed after analysis."
                )

        ops = self.conn.execute(
            "SELECT * FROM proposal_operations WHERE proposal_id = ? ORDER BY operation_order ASC",
            (proposal_id,),
        ).fetchall()
        now = datetime.now(UTC).isoformat()

        with db_transaction(self.conn, immediate=True):
            # Ensure source + immutable source version exist
            sid = row["source_document_id"]
            existing_src = self.conn.execute(
                "SELECT content_hash FROM project_sources WHERE source_id = ?",
                (sid,),
            ).fetchone()
            if not existing_src or existing_src["content_hash"] != row["source_content_hash"]:
                self.conn.execute(
                    """
                    INSERT INTO project_sources (
                        source_id, project_scope, source_type, relative_path, content_hash,
                        source_version, authority_level, parser_version, status, error_message,
                        first_seen_at, last_seen_at, last_processed_at, deleted_at
                    ) VALUES (?, ?, ?, ?, ?, '1.0', ?, '1.0.0', 'ACTIVE', '', ?, ?, ?, NULL)
                    ON CONFLICT(source_id) DO UPDATE SET
                        content_hash = excluded.content_hash,
                        source_type = excluded.source_type,
                        authority_level = excluded.authority_level,
                        last_seen_at = excluded.last_seen_at,
                        last_processed_at = excluded.last_processed_at,
                        deleted_at = NULL
                    """,
                    (
                        sid,
                        project_scope,
                        row["source_category"],
                        row["source_path"],
                        row["source_content_hash"],
                        row["source_category"],
                        now,
                        now,
                        now,
                    ),
                )
                prev_ver = self.conn.execute(
                    "SELECT version_id FROM project_source_versions WHERE source_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                    (sid,),
                ).fetchone()
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO project_source_versions (
                        version_id, source_id, project_scope, relative_path, content_hash,
                        source_version, authority_level, parser_version, supersedes_version_id, created_at
                    ) VALUES (?, ?, ?, ?, ?, '1.0', ?, '1.0.0', ?, ?)
                    """,
                    (
                        row["source_version_id"],
                        sid,
                        project_scope,
                        row["source_path"],
                        row["source_content_hash"],
                        row["source_category"],
                        prev_ver["version_id"] if prev_ver else None,
                        now,
                    ),
                )

            for op in ops:
                if op["status"] == "APPLIED":
                    continue
                item = json.loads(op["payload_json"])
                payload = item["payload"]
                op_type = op["operation_type"]
                if op_type in ("CONFLICT_HOLD", "UNRESOLVED_HOLD"):
                    raise ProposalIntegrationError(f"Cannot execute hold operation {op['operation_id']}")

                max_rev_row = self.conn.execute(
                    """
                    SELECT COALESCE(MAX(revision), 0) AS r FROM project_knowledge
                    WHERE project_scope = ? AND lower(canonical_name) = lower(?)
                    """,
                    (project_scope, item["canonical_name"]),
                ).fetchone()
                next_rev = int(max_rev_row["r"]) + 1
                new_kid = _deterministic_knowledge_id(
                    project_scope, sid, item["entity_type"], item["canonical_name"], next_rev
                )

                if op_type in ("REPLACE", "EXTEND") and item.get("existing_knowledge_id"):
                    self.conn.execute(
                        "UPDATE project_knowledge SET is_current = 0, tx_to = ? WHERE knowledge_id = ?",
                        (now, item["existing_knowledge_id"]),
                    )

                if op_type == "SUPERSEDE":
                    sup_ids = payload.get("superseded_target_ids") or (
                        [item["existing_knowledge_id"]] if item.get("existing_knowledge_id") else []
                    )
                    for target_id in sup_ids:
                        old_target = self.conn.execute(
                            "SELECT * FROM project_knowledge WHERE knowledge_id = ?",
                            (target_id,),
                        ).fetchone()
                        self.conn.execute(
                            """
                            UPDATE project_knowledge
                            SET superseded_by = ?, is_current = 0, valid_to = ?, tx_to = ?
                            WHERE knowledge_id = ?
                            """,
                            (new_kid, now, now, target_id),
                        )
                        if old_target:
                            sup_rev = int(old_target["revision"]) + 1
                            sup_kid = _deterministic_knowledge_id(
                                project_scope,
                                old_target["source_id"],
                                old_target["entity_type"],
                                old_target["canonical_name"],
                                sup_rev,
                            )
                            self.conn.execute(
                                """
                                INSERT OR IGNORE INTO project_knowledge (
                                    knowledge_id, project_scope, entity_type, canonical_name, description,
                                    source_id, source_section, extraction_method, confidence,
                                    plan_status, implementation_status, verification_status, deployment_status,
                                    revision, superseded_by, valid_from, valid_to, is_current, tx_from, tx_to, metadata_json
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'SUPERSEDED', ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
                                """,
                                (
                                    sup_kid,
                                    old_target["project_scope"],
                                    old_target["entity_type"],
                                    old_target["canonical_name"],
                                    old_target["description"],
                                    old_target["source_id"],
                                    old_target["source_section"],
                                    old_target["extraction_method"],
                                    float(old_target["confidence"]),
                                    old_target["implementation_status"],
                                    old_target["verification_status"],
                                    old_target["deployment_status"],
                                    sup_rev,
                                    new_kid,
                                    old_target["valid_from"],
                                    now,
                                    now,
                                    now,
                                    old_target["metadata_json"],
                                ),
                            )

                if fail_at_stage == "after_close_old":
                    raise RuntimeError("Injected integration failure after_close_old")

                meta_out = {
                    **(payload.get("metadata") or {}),
                    "proposal_id": proposal_id,
                    "approval_id": approval["approval_id"],
                    "classification": item["classification"],
                }
                self.conn.execute(
                    """
                    INSERT INTO project_knowledge (
                        knowledge_id, project_scope, entity_type, canonical_name, description,
                        source_id, source_section, extraction_method, confidence,
                        plan_status, implementation_status, verification_status, deployment_status,
                        revision, superseded_by, valid_from, valid_to, is_current, tx_from, tx_to, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'NOT_DEPLOYED', ?, NULL, ?, NULL, 1, ?, NULL, ?)
                    """,
                    (
                        new_kid,
                        project_scope,
                        item["entity_type"],
                        item["canonical_name"],
                        item["description"],
                        sid,
                        item["source_provenance"]["source_section"],
                        item["source_provenance"]["extraction_method"],
                        float(item["confidence"]),
                        payload["plan_status"],
                        payload["implementation_status"],
                        payload["verification_status"],
                        next_rev,
                        now,
                        now,
                        json.dumps(meta_out),
                    ),
                )

                if fail_at_stage == "after_insert_new":
                    raise RuntimeError("Injected integration failure after_insert_new")

                self.conn.execute(
                    "UPDATE proposal_operations SET status = 'APPLIED', applied_at = ?, target_knowledge_id = ? WHERE operation_id = ?",
                    (now, new_kid, op["operation_id"]),
                )

            if fail_at_stage == "before_commit":
                raise RuntimeError("Injected integration failure before_commit")

            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status="APPROVED",
                to_status="INTEGRATED",
                actor_id=approval["actor_id"],
                note=f"Atomically integrated {len(ops)} operation(s)",
                now=now,
            )
            self.conn.execute(
                "UPDATE knowledge_proposals SET lifecycle_status = 'INTEGRATED', integrated_at = ?, updated_at = ?, last_error = '' WHERE proposal_id = ?",
                (now, now, proposal_id),
            )

        if auto_index:
            return self.index_integrated_proposal(
                proposal_id=proposal_id,
                project_scope=project_scope,
                fail_at_stage=fail_at_stage,
            )

        res = self.get_proposal(proposal_id, project_scope=project_scope)
        res["idempotent_noop"] = False
        return res

    def index_integrated_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        fail_at_stage: str | None = None,
    ) -> dict[str, Any]:
        """Idempotently refresh FTS5 and semantic triplets for an INTEGRATED proposal, then transition to INDEXED."""
        row = self.conn.execute(
            "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
            (proposal_id, project_scope),
        ).fetchone()
        if not row:
            raise KeyError(f"Proposal '{proposal_id}' not found in project_scope '{project_scope}'.")
        if row["lifecycle_status"] == "INDEXED":
            res = self.get_proposal(proposal_id, project_scope=project_scope)
            res["idempotent_noop"] = True
            return res
        if row["lifecycle_status"] != "INTEGRATED":
            raise ProposalIntegrationError(
                f"Cannot index proposal in lifecycle_status='{row['lifecycle_status']}' (requires 'INTEGRATED')."
            )

        if fail_at_stage == "during_indexing":
            now_err = datetime.now(UTC).isoformat()
            with db_transaction(self.conn, immediate=True):
                self.conn.execute(
                    "UPDATE knowledge_proposals SET last_error = 'Injected failure during_indexing', updated_at = ? WHERE proposal_id = ?",
                    (now_err, proposal_id),
                )
            raise RuntimeError("Injected failure during_indexing")

        comparison = json.loads(row["comparison_json"])
        now = datetime.now(UTC).isoformat()
        with db_transaction(self.conn, immediate=True):
            # Refresh FTS for all items in this project's source_document_id (retire closed rows, upsert current)
            src_rows = self.conn.execute(
                "SELECT * FROM project_knowledge WHERE project_scope = ? AND source_id = ?",
                (project_scope, row["source_document_id"]),
            ).fetchall()
            for r in src_rows:
                if r["is_current"]:
                    upsert_fts_entry(
                        self.conn,
                        doc_id=r["knowledge_id"],
                        tier_name="project_knowledge",
                        entity_key=r["canonical_name"],
                        content_text=f"{r['entity_type']} {r['canonical_name']} {r['description']} {r['source_section']} Plan={r['plan_status']} Impl={r['implementation_status']} Ver={r['verification_status']}",
                        project=project_scope,
                    )
                else:
                    delete_fts_entry(self.conn, doc_id=r["knowledge_id"], tier_name="project_knowledge")

            # Also ensure replaced/extended/superseded target IDs from other sources are removed from current FTS
            for op in self.conn.execute("SELECT payload_json FROM proposal_operations WHERE proposal_id = ?", (proposal_id,)).fetchall():
                item = json.loads(op["payload_json"])
                if item.get("existing_knowledge_id"):
                    delete_fts_entry(self.conn, doc_id=item["existing_knowledge_id"], tier_name="project_knowledge")
                for sup_id in item["payload"].get("superseded_target_ids", []):
                    delete_fts_entry(self.conn, doc_id=sup_id, tier_name="project_knowledge")

            for rel in comparison.get("relations", []):
                self.semantic.add_fact(
                    subject=rel["subject"],
                    predicate=rel["predicate"],
                    target_object=rel["obj"],
                    confidence=float(rel.get("confidence", 1.0)),
                    provenance=f"upis_proposal:{project_scope}:{proposal_id}",
                    authority=row["source_category"],
                )

            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status="INTEGRATED",
                to_status="INDEXED",
                actor_id="upis-indexer",
                note="Refreshed FTS5 & semantic triplets idempotently",
                now=now,
            )
            self.conn.execute(
                "UPDATE knowledge_proposals SET lifecycle_status = 'INDEXED', indexed_at = ?, updated_at = ?, last_error = '' WHERE proposal_id = ?",
                (now, now, proposal_id),
            )

        return self.get_proposal(proposal_id, project_scope=project_scope)

    def get_proposal(self, proposal_id: str, *, project_scope: str | None = None) -> dict[str, Any]:
        if project_scope is not None:
            row = self.conn.execute(
                "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
                (proposal_id, project_scope),
            ).fetchone()
        else:
            row = self.conn.execute(
                "SELECT * FROM knowledge_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
        if not row:
            raise KeyError(f"Proposal '{proposal_id}' not found.")
        data = dict(row)
        data["explanation"] = json.loads(data.pop("explanation_json"))
        data["comparison"] = json.loads(data.pop("comparison_json"))
        data["conflict_refs"] = json.loads(data.pop("conflict_refs_json"))
        data["supersession_refs"] = json.loads(data.pop("supersession_refs_json"))
        data["validation"] = json.loads(data.pop("validation_json"))
        data["operations"] = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM proposal_operations WHERE proposal_id = ? ORDER BY operation_order ASC",
                (proposal_id,),
            ).fetchall()
        ]
        data["approvals"] = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM approval_records WHERE proposal_id = ? ORDER BY decided_at ASC",
                (proposal_id,),
            ).fetchall()
        ]
        data["history"] = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM proposal_lifecycle_events WHERE proposal_id = ? ORDER BY created_at ASC, rowid ASC",
                (proposal_id,),
            ).fetchall()
        ]
        return data

    def list_proposals(
        self,
        project_scope: str,
        *,
        lifecycle_status: str | None = None,
    ) -> list[dict[str, Any]]:
        if lifecycle_status is not None:
            rows = self.conn.execute(
                "SELECT proposal_id FROM knowledge_proposals WHERE project_scope = ? AND lifecycle_status = ? ORDER BY created_at DESC",
                (project_scope, lifecycle_status),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT proposal_id FROM knowledge_proposals WHERE project_scope = ? ORDER BY created_at DESC",
                (project_scope,),
            ).fetchall()
        return [self.get_proposal(r["proposal_id"], project_scope=project_scope) for r in rows]
