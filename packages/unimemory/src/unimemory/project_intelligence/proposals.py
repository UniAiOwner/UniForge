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

from unimemory.db import db_transaction
from unimemory.project_intelligence.comparison import PlanComparator
from unimemory.project_intelligence.proposal_governance import (
    ALLOWED_PROPOSAL_TRANSITIONS,
    AUTHORIZED_HUMAN_ACTOR_TYPES,
    ApprovalGovernanceError,
    InvalidProposalTransitionError,
    ProposalIntegrationError,
    ProposalLifecycleStatus,
    _confine_relative_path,
    _deterministic_knowledge_id,
    _source_id,
    _verify_unigov_proposal_decision,
    upis_proposal_approval_scope,
    upis_proposal_operation_id,
)
from unimemory.project_intelligence.proposal_integration import _ProposalIntegrationMixin
from unimemory.project_intelligence.proposal_staging import _ProposalStagingMixin
from unimemory.semantic import SemanticGraphManager

__all__ = [
    "ALLOWED_PROPOSAL_TRANSITIONS",
    "AUTHORIZED_HUMAN_ACTOR_TYPES",
    "ApprovalGovernanceError",
    "InvalidProposalTransitionError",
    "KnowledgeProposalManager",
    "ProposalIntegrationError",
    "ProposalLifecycleStatus",
    "_confine_relative_path",
    "_deterministic_knowledge_id",
    "_source_id",
    "_verify_unigov_proposal_decision",
    "upis_proposal_approval_scope",
    "upis_proposal_operation_id",
]


class KnowledgeProposalManager(_ProposalStagingMixin, _ProposalIntegrationMixin):
    """Manages UPIS Phase 3 proposal staging, validation, governance, and atomic integration."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ) -> None:
        self.conn = conn
        self.comparator = PlanComparator(conn)
        self.semantic = SemanticGraphManager(
            conn,
            project_scope=project_scope,
            expected_database_path=expected_database_path,
        )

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

    def _ensure_unigov_link_table(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS proposal_unigov_links (
                link_id TEXT PRIMARY KEY,
                proposal_id TEXT NOT NULL,
                project_scope TEXT NOT NULL,
                proposal_revision INTEGER NOT NULL,
                content_hash TEXT NOT NULL,
                decision TEXT NOT NULL,
                governance_approval_request_id TEXT NOT NULL UNIQUE,
                governance_operation_id TEXT NOT NULL,
                credential_sha256 TEXT NOT NULL,
                key_id TEXT NOT NULL,
                approver_id TEXT NOT NULL,
                approver_role TEXT NOT NULL,
                linked_at TEXT NOT NULL
            )
            """
        )

    def approve_with_unigov(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        governance_db_path: Path | str,
        approval_request_id: str,
        decision: str = "APPROVED",
        rationale: str = "",
    ) -> dict[str, Any]:
        """Apply a proposal decision strictly backed by a verified UniGov HUMAN_APPROVED record."""
        norm_decision = decision.strip().upper()
        if norm_decision not in ("APPROVED", "REJECTED", "DEFERRED"):
            raise ValueError(f"Unsupported proposal decision '{decision}'.")
        req_id = approval_request_id.strip()
        if not req_id:
            raise ApprovalGovernanceError("approval_request_id is required for UniGov-governed proposal decision.")

        row = self.conn.execute(
            "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
            (proposal_id, project_scope),
        ).fetchone()
        if not row:
            raise KeyError(f"Proposal '{proposal_id}' not found in project_scope '{project_scope}'.")

        scope = upis_proposal_approval_scope(
            proposal_id,
            project_scope,
            int(row["proposal_revision"]),
            str(row["content_hash"]),
            decision=norm_decision,
        )
        operation_id = upis_proposal_operation_id(scope)
        provenance = _verify_unigov_proposal_decision(
            governance_db_path,
            approval_request_id=req_id,
            operation_id=operation_id,
            scope=scope,
        )

        self._ensure_unigov_link_table()
        existing_link = self.conn.execute(
            "SELECT proposal_id, decision FROM proposal_unigov_links WHERE governance_approval_request_id = ?",
            (req_id,),
        ).fetchone()
        if existing_link is not None:
            if str(existing_link["proposal_id"]) != proposal_id or str(existing_link["decision"]) != norm_decision:
                raise ApprovalGovernanceError("UniGov approval_request_id is already bound to a different proposal.")
            res = self.get_proposal(proposal_id, project_scope=project_scope)
            res["idempotent_reuse"] = True
            return res

        stager_row = self.conn.execute(
            """
            SELECT actor_id FROM proposal_lifecycle_events
            WHERE proposal_id = ? AND project_scope = ? AND to_status = 'DETECTED'
            ORDER BY created_at ASC LIMIT 1
            """,
            (proposal_id, project_scope),
        ).fetchone()
        if stager_row and str(stager_row["actor_id"]).strip().lower() == provenance["actor_id"].lower():
            raise ApprovalGovernanceError(
                f"Self-approval forbidden: actor '{provenance['actor_id']}' staged proposal '{proposal_id}'."
            )

        cur_status = row["lifecycle_status"]
        if cur_status not in ALLOWED_PROPOSAL_TRANSITIONS or norm_decision not in ALLOWED_PROPOSAL_TRANSITIONS[cur_status]:
            raise InvalidProposalTransitionError(
                f"Cannot decide '{norm_decision}' from lifecycle_status '{cur_status}'."
            )

        actor_role = provenance["actor_role"]
        actor_type = "founder" if actor_role == "founder" else ("human" if actor_role == "human-operator" else "governor")
        now = datetime.now(UTC).isoformat()
        approval_id = f"appr-{uuid.uuid4().hex[:12]}"
        link_id = f"ulnk-{hashlib.sha256(req_id.encode('utf-8')).hexdigest()[:16]}"
        note = rationale or f"UniGov verified {norm_decision} ({req_id})"

        with db_transaction(self.conn, immediate=True):
            self.conn.execute(
                """
                INSERT INTO proposal_unigov_links (
                    link_id, proposal_id, project_scope, proposal_revision, content_hash,
                    decision, governance_approval_request_id, governance_operation_id,
                    credential_sha256, key_id, approver_id, approver_role, linked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    link_id,
                    proposal_id,
                    project_scope,
                    int(row["proposal_revision"]),
                    str(row["content_hash"]),
                    norm_decision,
                    req_id,
                    operation_id,
                    provenance["credential_sha256"],
                    provenance["key_id"],
                    provenance["actor_id"],
                    actor_role,
                    now,
                ),
            )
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
                    str(row["content_hash"]),
                    norm_decision,
                    provenance["actor_id"],
                    actor_type,
                    note,
                    now,
                ),
            )
            self._record_transition(
                proposal_id=proposal_id,
                project_scope=project_scope,
                from_status=cur_status,
                to_status=norm_decision,
                actor_id=provenance["actor_id"],
                note=note,
                now=now,
            )
            self.conn.execute(
                "UPDATE knowledge_proposals SET lifecycle_status = ?, resolved_at = ?, updated_at = ? WHERE proposal_id = ?",
                (norm_decision, now, now, proposal_id),
            )
        res = self.get_proposal(proposal_id, project_scope=project_scope)
        res["unigov_approval_request_id"] = req_id
        res["idempotent_reuse"] = False
        return res

    def decide_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        decision: str,
        actor_id: str = "",
        actor_type: str = "",
        rationale: str = "",
        governance_db_path: Path | str | None = None,
        approval_request_id: str | None = None,
        require_unigov: bool = False,
    ) -> dict[str, Any]:
        """Apply an explicit authorized human decision (APPROVED, REJECTED, DEFERRED)."""
        if require_unigov or governance_db_path is not None or approval_request_id is not None:
            if governance_db_path is None or not (approval_request_id or "").strip():
                raise ApprovalGovernanceError(
                    "UniGov-governed proposal decision requires both governance_db_path and approval_request_id."
                )
            return self.approve_with_unigov(
                proposal_id=proposal_id,
                project_scope=project_scope,
                governance_db_path=governance_db_path,
                approval_request_id=str(approval_request_id),
                decision=decision,
                rationale=rationale,
            )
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
