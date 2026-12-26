"""UPIS Proposal Staging Mixin for KnowledgeProposalManager."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.db import db_transaction
from unimemory.project_intelligence.proposal_governance import (
    _confine_relative_path,
    _source_id,
)


class _ProposalStagingMixin:
    """Staging and analysis persistence methods for KnowledgeProposalManager."""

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

